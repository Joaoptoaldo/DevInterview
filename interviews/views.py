from django.core.paginator import Paginator
from django.contrib import messages
from django.db import IntegrityError, connection, transaction
from django.db.models import Count, Q
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from .decorators import staff_required
from .forms import (
    EvaluationCriterionForm,
    InterviewForm,
    QuestionForm,
)
from .models import (
    EvaluationCriterion,
    Interview,
    Question,
)


def _add_integrity_conflict_error(
    form,
    queryset,
    error,
    *,
    constraint_name,
    sqlite_error,
    field,
    message,
):
    original_error = error.__cause__ or error
    diagnostic_name = getattr(
        getattr(original_error, "diag", None),
        "constraint_name",
        None,
    )

    if diagnostic_name is not None:
        if diagnostic_name != constraint_name:
            return False
    elif (
        connection.vendor != "sqlite"
        or str(original_error) != sqlite_error
    ):
        return False

    if not queryset.exists():
        return False

    form.add_error(field, message)
    return True


# Gerenciamento de entrevistas

def interview_list(request):
    """Exibe a lista paginada de entrevistas publicadas"""
    interviews = (
        Interview.objects
        .filter(is_published=True)
        .annotate(question_count=Count("questions"))
        .order_by("title")
    )

    paginator = Paginator(interviews, 9)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "interviews/interview_list.html",
        {
            "interviews": page_obj,
            "page_obj": page_obj,
            "total_interviews": paginator.count,
        },
    )

def interview_detail(request, slug):
    """exibe os detalhes de uma entrevista publicada"""
    interview = get_object_or_404(
        Interview.objects.annotate(
            question_count=Count("questions")
        ),
        slug=slug,
        is_published=True,
    )

    return render(
        request,
        "interviews/interview_detail.html",
        {"interview": interview},
    )


@staff_required
def manage_interview_list(request):
    """exibe a lista paginada de entrevistas cadastradas para usuários com permissão de staff"""
    search = request.GET.get("q", "").strip()

    interviews = (
        Interview.objects
        .annotate(question_count=Count("questions"))
        .order_by("title")
    )

    if search:
        interviews = interviews.filter(
            Q(title__icontains=search)
            | Q(area__icontains=search)
        )

    paginator = Paginator(interviews, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "interviews/management/interview_list.html",
        {
            "interviews": page_obj,
            "page_obj": page_obj,
            "search": search,
        },
    )


@staff_required
def manage_interview_create(request):
    """exibe o formulário para criar uma nova entrevista"""
    form = InterviewForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                interview = form.save()
        except IntegrityError as error:
            conflicts = Interview.objects.filter(
                slug=form.cleaned_data["slug"],
            )
            if form.instance.pk:
                conflicts = conflicts.exclude(pk=form.instance.pk)

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="interviews_interview_slug_key",
                sqlite_error=(
                    "UNIQUE constraint failed: interviews_interview.slug"
                ),
                field="slug",
                message=(
                    "Este identificador já está sendo utilizado. "
                    "Informe outro identificador ou tente novamente."
                ),
            ):
                raise

        else:
            messages.success(
                request,
                "Entrevista cadastrada com sucesso!",
            )

            return redirect(
                "interviews:manage_question_list",
                interview_id=interview.pk,
            )

    return render(
        request,
        "interviews/management/interview_form.html",
        {
            "form": form,
            "page_title": "Nova entrevista",
        },
    )


@staff_required
def manage_interview_update(request, interview_id):
    """exibe o formulário para editar uma entrevista existente"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    form = InterviewForm(
        request.POST or None,
        instance=interview,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError as error:
            conflicts = Interview.objects.filter(
                slug=form.cleaned_data["slug"],
            ).exclude(pk=interview.pk)

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="interviews_interview_slug_key",
                sqlite_error=(
                    "UNIQUE constraint failed: interviews_interview.slug"
                ),
                field="slug",
                message=(
                    "Este identificador já está sendo utilizado. "
                    "Informe outro identificador ou tente novamente."
                ),
            ):
                raise
        else:
            messages.success(
                request,
                "Entrevista atualizada com sucesso!",
            )

            return redirect(
                "interviews:manage_question_list",
                interview_id=interview.pk,
            )

    return render(
        request,
        "interviews/management/interview_form.html",
        {
            "form": form,
            "page_title": "Editar entrevista",
        },
    )


@staff_required
def manage_question_list(request, interview_id):
    """exibe a lista de perguntas cadastradas para uma entrevista"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    questions = (
        interview.questions
        .annotate(criterion_count=Count("criteria"))
        .order_by("position")
    )

    return render(
        request,
        "interviews/management/question_list.html",
        {
            "interview": interview,
            "questions": questions,
        },
    )


@staff_required
def manage_question_create(request, interview_id):
    """exibe o formulário para criar uma nova pergunta em uma entrevista"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    form = QuestionForm(
        request.POST or None,
        interview=interview,
    )

    if request.method == "POST" and form.is_valid():
        question = form.save(commit=False)
        question.interview = interview
        try:
            with transaction.atomic():
                question.save()
        except IntegrityError as error:
            conflicts = Question.objects.filter(
                interview=interview,
                position=form.cleaned_data["position"],
            )

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="uniq_question_pos_interview",
                sqlite_error=(
                    "UNIQUE constraint failed: "
                    "interviews_question.interview_id, "
                    "interviews_question.position"
                ),
                field="position",
                message=(
                    "Já existe uma pergunta nesta posição. "
                    "Escolha outra posição."
                ),
            ):
                raise

        else:
            messages.success(
                request,
                "Pergunta cadastrada com sucesso!",
            )

            return redirect(
                "interviews:manage_criterion_list",
                interview_id=interview.pk,
                question_id=question.pk,
            )

    return render(
        request,
        "interviews/management/question_form.html",
        {
            "form": form,
            "interview": interview,
            "page_title": "Nova pergunta",
        },
    )


@staff_required
def manage_question_update(request, interview_id, question_id):
    """exibe o formulário para editar uma pergunta existente em uma entrevista"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    form = QuestionForm(
        request.POST or None,
        instance=question,
        interview=interview,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError as error:
            conflicts = Question.objects.filter(
                interview=interview,
                position=form.cleaned_data["position"],
            ).exclude(pk=question.pk)

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="uniq_question_pos_interview",
                sqlite_error=(
                    "UNIQUE constraint failed: "
                    "interviews_question.interview_id, "
                    "interviews_question.position"
                ),
                field="position",
                message=(
                    "Já existe uma pergunta nesta posição. "
                    "Escolha outra posição."
                ),
            ):
                raise
        else:
            messages.success(
                request,
                "Pergunta atualizada com sucesso!",
            )

            return redirect(
                "interviews:manage_question_list",
                interview_id=interview.pk,
            )

    return render(
        request,
        "interviews/management/question_form.html",
        {
            "form": form,
            "interview": interview,
            "page_title": "Editar pergunta",
        },
    )


# Gerenciamento de critérios de avaliação

@staff_required
def manage_criterion_list(request, interview_id, question_id):
    """exibe a lista de critérios de avaliação cadastrados para uma pergunta"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    criteria = question.criteria.all()

    return render(
        request,
        "interviews/management/criterion_list.html",
        {
            "interview": interview,
            "question": question,
            "criteria": criteria,
        },
    )


@staff_required
def manage_criterion_create(request, interview_id, question_id):
    """exibe o formulário para criar um novo critério de avaliação para uma pergunta"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    form = EvaluationCriterionForm(
        request.POST or None,
        question=question,
    )

    if request.method == "POST" and form.is_valid():
        criterion = form.save(commit=False)
        criterion.question = question
        try:
            with transaction.atomic():
                criterion.save()
        except IntegrityError as error:
            conflicts = EvaluationCriterion.objects.filter(
                question=question,
                position=form.cleaned_data["position"],
            )

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="uniq_criterion_pos_question",
                sqlite_error=(
                    "UNIQUE constraint failed: "
                    "interviews_evaluationcriterion.question_id, "
                    "interviews_evaluationcriterion.position"
                ),
                field="position",
                message=(
                    "Já existe um critério nesta posição. "
                    "Escolha outra posição."
                ),
            ):
                raise

        else:
            messages.success(
                request,
                "Critério cadastrado com sucesso!",
            )

            return redirect(
                "interviews:manage_criterion_list",
                interview_id=interview.pk,
                question_id=question.pk,
            )

    return render(
        request,
        "interviews/management/criterion_form.html",
        {
            "form": form,
            "interview": interview,
            "question": question,
            "page_title": "Novo critério",
        },
    )


@staff_required
def manage_criterion_update(
    request,
    interview_id,
    question_id,
    criterion_id,
):
    """exibe o formulário para editar um critério de avaliação existente"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    criterion = get_object_or_404(
        EvaluationCriterion,
        pk=criterion_id,
        question=question,
    )

    form = EvaluationCriterionForm(
        request.POST or None,
        instance=criterion,
        question=question,
    )

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError as error:
            conflicts = EvaluationCriterion.objects.filter(
                question=question,
                position=form.cleaned_data["position"],
            ).exclude(pk=criterion.pk)

            if not _add_integrity_conflict_error(
                form,
                conflicts,
                error,
                constraint_name="uniq_criterion_pos_question",
                sqlite_error=(
                    "UNIQUE constraint failed: "
                    "interviews_evaluationcriterion.question_id, "
                    "interviews_evaluationcriterion.position"
                ),
                field="position",
                message=(
                    "Já existe um critério nesta posição. "
                    "Escolha outra posição."
                ),
            ):
                raise
        else:
            messages.success(
                request,
                "Critério atualizado com sucesso!",
            )

            return redirect(
                "interviews:manage_criterion_list",
                interview_id=interview.pk,
                question_id=question.pk,
            )

    return render(
        request,
        "interviews/management/criterion_form.html",
        {
            "form": form,
            "interview": interview,
            "question": question,
            "page_title": "Editar critério",
        },
    )


# Exclusões

def _confirm_delete(
    request,
    *,
    obj,
    page_title,
    cancel_url,
    redirect_url,
    success_message,
):
    """exibe a tela de confirmação de exclusão de um registro"""
    if request.method == "POST":
        try:
            obj.delete()

        except ProtectedError:
            messages.error(
                request,
                "Este registro possui histórico associado "
                "e não pode ser excluído.",
            )

        else:
            messages.success(
                request,
                success_message,
            )

        return redirect(redirect_url)

    return render(
        request,
        "interviews/management/confirm_delete.html",
        {
            "object": obj,
            "page_title": page_title,
            "cancel_url": cancel_url,
        },
    )


@staff_required
@require_http_methods(["GET", "POST"])
def manage_interview_delete(request, interview_id):
    """exibe a tela de confirmação de exclusão de uma entrevista"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    return _confirm_delete(
        request,
        obj=interview,
        page_title="Excluir entrevista",
        cancel_url=reverse("interviews:manage_interview_list"),
        redirect_url=reverse("interviews:manage_interview_list"),
        success_message="Entrevista excluída.",
    )


@staff_required
@require_http_methods(["GET", "POST"])
def manage_question_delete(request, interview_id, question_id):
    """exibe a tela de confirmação de exclusão de uma pergunta"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    return _confirm_delete(
        request,
        obj=question,
        page_title="Excluir pergunta",
        cancel_url=reverse(
            "interviews:manage_question_list",
            args=[interview.pk],
        ),
        redirect_url=reverse(
            "interviews:manage_question_list",
            args=[interview.pk],
        ),
        success_message="Pergunta excluída.",
    )


@staff_required
@require_http_methods(["GET", "POST"])
def manage_criterion_delete(
    request,
    interview_id,
    question_id,
    criterion_id,
):
    """exibe a tela de confirmação de exclusão de um critério de avaliação"""
    interview = get_object_or_404(
        Interview,
        pk=interview_id,
    )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=interview,
    )

    criterion = get_object_or_404(
        EvaluationCriterion,
        pk=criterion_id,
        question=question,
    )

    return _confirm_delete(
        request,
        obj=criterion,
        page_title="Excluir critério",
        cancel_url=reverse(
            "interviews:manage_criterion_list",
            args=[interview.pk, question.pk],
        ),
        redirect_url=reverse(
            "interviews:manage_criterion_list",
            args=[interview.pk, question.pk],
        ),
        success_message="Critério excluído.",
    )