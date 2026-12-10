from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from interviews.models import Interview, Question
from .models import (
    Answer,
    CriterionAssessment,
    InterviewSession,
)


@transaction.atomic
def start_interview_session(*, user, interview: Interview):
    """Inicia uma sessão para uma entrevista publicada com perguntas e critérios"""

    if not interview.is_published:
        raise ValidationError(
            "Esta entrevista não está disponível."
        )

    if not interview.questions.exists():
        raise ValidationError(
            "Esta entrevista ainda não possui perguntas."
        )

    if interview.questions.filter(criteria__isnull=True).exists():
        raise ValidationError(
            "Esta entrevista possui perguntas sem critérios de avaliação."
        )

    session = InterviewSession.objects.create(
        user=user,
        interview=interview,
    )

    return session


@transaction.atomic
def save_answer(*, session, question: Question, response: str):
    """Cria ou atualiza a resposta de uma pergunta em uma sessão de entrevista"""

    session = InterviewSession.objects.select_for_update().get(
        pk=session.pk,
    )

    if session.status != InterviewSession.Status.IN_PROGRESS:
        raise ValidationError(
            "Esta entrevista já foi concluída."
        )

    if question.interview_id != session.interview_id:
        raise ValidationError(
            "Esta pergunta não pertence à entrevista selecionada."
        )

    response = response.strip()

    if not response:
        raise ValidationError(
            "A resposta não pode estar vazia."
        )

    answer, created = Answer.objects.update_or_create(
        session=session,
        question=question,
        defaults={
            "response": response,
        },
    )

    return answer


@transaction.atomic
def save_criterion_assessments(
    *,
    session,
    answer,
    evaluations,
):
    """Salva as autoavaliações dos critérios de uma resposta"""

    session = InterviewSession.objects.select_for_update().get(
        pk=session.pk,
    )

    if session.status != InterviewSession.Status.IN_PROGRESS:
        raise ValidationError(
            "Esta entrevista já foi concluída."
        )

    if answer.session_id != session.pk:
        raise ValidationError(
            "Esta resposta não pertence à sessão selecionada."
        )

    if answer.question.interview_id != session.interview_id:
        raise ValidationError(
            "A pergunta não pertence à entrevista selecionada."
        )

    criteria = list(answer.question.criteria.all())

    if not criteria:
        raise ValidationError(
            "Esta pergunta ainda não possui critérios de avaliação."
        )

    expected_ids = {criterion.pk for criterion in criteria}

    if set(evaluations.keys()) != expected_ids:
        raise ValidationError(
            "Os critérios enviados não correspondem aos critérios da pergunta."
        )

    for criterion in criteria:
        CriterionAssessment.objects.update_or_create(
            answer=answer,
            criterion=criterion,
            defaults={
                "met": evaluations[criterion.pk],
            },
        )


def get_session_completion_errors(*, session):
    """retorna os problemas que impedem a conclusão de uma sessão"""

    questions = list(
        session.interview.questions
        .prefetch_related("criteria")
        .order_by("position")
    )

    if not questions:
        return [
            "A entrevista não possui perguntas cadastradas."
        ]

    answers = list(
        session.answers
        .select_related("question")
        .prefetch_related("assessments")
    )

    answers_by_question = {
        answer.question_id: answer
        for answer in answers
        if answer.question.interview_id == session.interview_id
    }

    errors = []

    for question in questions:
        criteria_ids = {
            criterion.pk
            for criterion in question.criteria.all()
        }

        if not criteria_ids:
            errors.append(
                f"A pergunta {question.position} "
                "não possui critérios cadastrados."
            )
            continue

        answer = answers_by_question.get(question.pk)

        if answer is None:
            errors.append(
                f"A pergunta {question.position} "
                "ainda não foi respondida."
            )
            continue

        assessed_ids = {
            assessment.criterion_id
            for assessment in answer.assessments.all()
        }

        missing_ids = criteria_ids - assessed_ids
        unexpected_ids = assessed_ids - criteria_ids

        if missing_ids:
            errors.append(
                f"A pergunta {question.position} "
                "possui critérios pendentes."
            )

        if unexpected_ids:
            errors.append(
                f"A pergunta {question.position} "
                "possui avaliações inválidas."
            )

    return errors


@transaction.atomic
def complete_interview_session(*, session):
    """valida e conclui uma sessão de entrevista"""

    session = InterviewSession.objects.select_for_update().get(
        pk=session.pk,
    )

    if session.status != InterviewSession.Status.IN_PROGRESS:
        raise ValidationError(
            "Esta entrevista não está em andamento."
        )

    errors = get_session_completion_errors(session=session)

    if errors:
        raise ValidationError(errors)

    session.status = InterviewSession.Status.COMPLETED
    session.completed_at = timezone.now()

    session.save(
        update_fields=["status", "completed_at"]
    )

    return session