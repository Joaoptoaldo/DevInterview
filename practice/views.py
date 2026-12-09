from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from interviews.models import Interview, Question

from .forms import AnswerForm, CriterionAssessmentForm
from .models import InterviewSession
from .services import (
    complete_interview_session,
    get_session_completion_errors,
    save_answer,
    save_criterion_assessments,
    start_interview_session,
)


# Início e visualização de sessões

@login_required
@require_POST
def start_interview(request, slug):
    """inicia uma nova sessão de entrevista para o usuário autenticado"""
    interview = get_object_or_404(
        Interview,
        slug=slug,
        is_published=True,
    )

    try:
        session = start_interview_session(
            user=request.user,
            interview=interview,
        )

    except ValidationError as error:
        for message in error.messages:
            messages.error(request, message)

        return redirect(
            "interviews:interview_detail",
            slug=slug,
        )

    messages.success(
        request,
        "Sua entrevista foi iniciada!",
    )

    return redirect(
        "practice:session_detail",
        session_id=session.pk,
    )


@login_required
def session_detail(request, session_id):
    """exibe os detalhes de uma sessão de entrevista em andamento ou concluída"""
    session = get_object_or_404(
        InterviewSession.objects.select_related("interview"),
        pk=session_id,
        user=request.user,
    )

    if session.status == InterviewSession.Status.COMPLETED:
        return redirect(
            "practice:session_result",
            session_id=session.pk,
        )

    questions = list(
        session.interview.questions
        .prefetch_related("criteria")
        .order_by("position")
    )

    answers_by_question = {
        answer.question_id: answer
        for answer in (
            session.answers
            .filter(question__interview=session.interview)
            .prefetch_related("assessments")
        )
    }

    answered_question_ids = set(answers_by_question.keys())

    for question in questions:
        criteria_ids = {
            criterion.pk
            for criterion in question.criteria.all()
        }
        answer = answers_by_question.get(question.pk)

        question.has_criteria = bool(criteria_ids)
        question.is_answered = answer is not None

        if answer is not None and criteria_ids:
            assessed_ids = {
                assessment.criterion_id
                for assessment in answer.assessments.all()
            }
            question.is_assessed = criteria_ids.issubset(assessed_ids)
        else:
            question.is_assessed = False

    completion_errors = get_session_completion_errors(
        session=session,
    )

    return render(
        request,
        "practice/session_detail.html",
        {
            "session": session,
            "questions": questions,
            "answered_question_ids": answered_question_ids,
            "completion_errors": completion_errors,
            "can_complete": not completion_errors,
        },
    )


# Respostas e navegação entre perguntas

@login_required
def question_detail(request, session_id, question_id):
    """exibe os detalhes de uma pergunta em uma sessão de entrevista,
    permitindo que o usuário responda à pergunta e navegue entre as perguntas"""
    session = get_object_or_404(
        InterviewSession.objects.select_related("interview"),
        pk=session_id,
        user=request.user,
    )

    if session.status != InterviewSession.Status.IN_PROGRESS:
        messages.error(
            request,
            "Esta entrevista já foi concluída.",
        )

        return redirect(
            "practice:session_detail",
            session_id=session.pk,
        )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=session.interview,
    )

    answer = session.answers.filter(
        question=question,
    ).first()

    if request.method == "POST":
        form = AnswerForm(
            request.POST,
            instance=answer,
        )

        if form.is_valid():
            try:
                save_answer(
                    session=session,
                    question=question,
                    response=form.cleaned_data["response"],
                )

            except ValidationError as error:
                form.add_error(None, error)

            else:
                messages.success(
                    request,
                    "Resposta salva com sucesso!",
                )

                return redirect(
                    "practice:question_detail",
                    session_id=session.pk,
                    question_id=question.pk,
                )

    else:
        form = AnswerForm(instance=answer)

    questions = list(
        session.interview.questions.all()
    )

    current_index = next(
        index
        for index, item in enumerate(questions)
        if item.pk == question.pk
    )

    previous_question = (
        questions[current_index - 1]
        if current_index > 0
        else None
    )

    next_question = (
        questions[current_index + 1]
        if current_index < len(questions) - 1
        else None
    )

    return render(
        request,
        "practice/question_detail.html",
        {
            "session": session,
            "question": question,
            "form": form,
            "answer": answer,
            "question_number": current_index + 1,
            "total_questions": len(questions),
            "previous_question": previous_question,
            "next_question": next_question,
        },
    )


# Autoavaliação dos critérios

@login_required
def assessment_detail(request, session_id, question_id):
    """exibe os detalhes da autoavaliação de uma pergunta em uma sessão de entrevista,
    permitindo que o usuário avalie os critérios da pergunta"""
    session = get_object_or_404(
        InterviewSession.objects.select_related("interview"),
        pk=session_id,
        user=request.user,
    )

    if session.status == InterviewSession.Status.COMPLETED:
        return redirect(
            "practice:session_result",
            session_id=session.pk,
        )

    question = get_object_or_404(
        Question,
        pk=question_id,
        interview=session.interview,
    )

    answer = session.answers.filter(
        question=question,
    ).first()

    if not answer:
        messages.error(
            request,
            "Você deve responder à pergunta antes de acessar a autoavaliação.",
        )

        return redirect(
            "practice:question_detail",
            session_id=session.pk,
            question_id=question.pk,
        )

    criteria = list(question.criteria.all())

    if not criteria:
        messages.error(
            request,
            "Esta pergunta ainda não possui critérios cadastrados.",
        )

        return redirect(
            "practice:question_detail",
            session_id=session.pk,
            question_id=question.pk,
        )

    assessments = list(
        answer.assessments
        .filter(criterion__question=question)
        .select_related("criterion")
    )

    form = CriterionAssessmentForm(
        request.POST if request.method == "POST" else None,
        criteria=criteria,
        assessments=assessments,
    )

    if request.method == "POST" and form.is_valid():
        try:
            save_criterion_assessments(
                session=session,
                answer=answer,
                evaluations=form.get_evaluations(),
            )

        except ValidationError as error:
            form.add_error(None, error)

        else:
            messages.success(
                request,
                "Autoavaliação salva com sucesso!",
            )

            return redirect(
                "practice:session_detail",
                session_id=session.pk,
            )

    return render(
        request,
        "practice/assessment_detail.html",
        {
            "session": session,
            "question": question,
            "answer": answer,
            "form": form,
        },
    )


# Conclusão da sessão

@login_required
@require_POST
def complete_session(request, session_id):
    """marca a sessão de entrevista como concluída,
    se todos os critérios forem atendidos"""
    session = get_object_or_404(
        InterviewSession,
        pk=session_id,
        user=request.user,
    )

    try:
        complete_interview_session(
            session=session,
        )

    except ValidationError as error:
        for message in error.messages:
            messages.error(request, message)

        return redirect(
            "practice:session_detail",
            session_id=session.pk,
        )

    messages.success(
        request,
        "Entrevista concluída com sucesso!",
    )

    return redirect(
        "practice:session_result",
        session_id=session.pk,
    )


# Resultados e histórico

@login_required
def session_result(request, session_id):
    """exibe o resultado da sessão de entrevista concluída,
    incluindo a pontuação e os critérios atendidos"""
    session = get_object_or_404(
        InterviewSession.objects.select_related("interview"),
        pk=session_id,
        user=request.user,
    )

    if session.status != InterviewSession.Status.COMPLETED:
        messages.info(
            request,
            "Conclua a entrevista para visualizar o resultado.",
        )

        return redirect(
            "practice:session_detail",
            session_id=session.pk,
        )

    answers = list(
        session.answers
        .filter(question__interview=session.interview)
        .select_related("question")
        .prefetch_related("assessments__criterion")
        .order_by("question__position")
    )

    assessments = [
        assessment
        for answer in answers
        for assessment in answer.assessments.all()
    ]

    total_criteria = len(assessments)

    met_criteria = sum(
        1 for assessment in assessments
        if assessment.met
    )

    score = (
        round(met_criteria / total_criteria * 100)
        if total_criteria
        else 0
    )

    return render(
        request,
        "practice/session_result.html",
        {
            "session": session,
            "answers": answers,
            "answered_count": len(answers),
            "total_questions": session.interview.questions.count(),
            "total_criteria": total_criteria,
            "met_criteria": met_criteria,
            "score": score,
        },
    )


@login_required
def session_history(request):
    """exibe o histórico paginado de sessões de entrevista do usuário autenticado,
    incluindo a pontuação e os critérios atendidos em cada sessão"""
    sessions_qs = (
        InterviewSession.objects
        .filter(user=request.user)
        .select_related("interview")
        .prefetch_related("answers__assessments")
        .order_by("-started_at")
    )

    paginator = Paginator(sessions_qs, 10)
    page_obj = paginator.get_page(request.GET.get("page"))

    sessions = list(page_obj)

    for session in sessions:
        assessments = [
            assessment
            for answer in session.answers.all()
            for assessment in answer.assessments.all()
        ]

        session.total_criteria = len(assessments)

        session.met_criteria = sum(
            1 for assessment in assessments
            if assessment.met
        )

        session.score = (
            round(
                session.met_criteria
                / session.total_criteria
                * 100
            )
            if session.total_criteria
            else 0
        )

    return render(
        request,
        "practice/session_history.html",
        {
            "sessions": page_obj,
            "page_obj": page_obj,
        },
    )