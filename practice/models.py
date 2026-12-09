import uuid

from django.conf import settings
from django.db import models


class InterviewSession(models.Model):
    """modelo que representa uma sessão de entrevista, com usuário,
    entrevista, status, data de início e data de conclusão"""

    class Status(models.TextChoices):
        IN_PROGRESS = "IN_PROGRESS", "Em andamento"
        COMPLETED = "COMPLETED", "Concluída"

    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="interview_sessions",
    )

    interview = models.ForeignKey(
        "interviews.Interview",
        on_delete=models.PROTECT,
        related_name="sessions",
    )

    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )

    started_at = models.DateTimeField(auto_now_add=True)

    completed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-started_at"]
        verbose_name = "Sessão de entrevista"
        verbose_name_plural = "Sessões de entrevista"

    def __str__(self):
        return f"{self.user} - {self.interview.title}"


class Answer(models.Model):
    """modelo que representa uma resposta de uma pergunta em uma sessão de entrevista,
    com sessão, pergunta, resposta, data de criação e data de atualização"""

    session = models.ForeignKey(
        InterviewSession,
        on_delete=models.CASCADE,
        related_name="answers",
    )

    question = models.ForeignKey(
        "interviews.Question",
        on_delete=models.PROTECT,
        related_name="answers",
    )

    response = models.TextField()

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["question__position"]
        constraints = [
            models.UniqueConstraint(
                fields=["session", "question"],
                name="uniq_answer_session_question",
            )
        ]
        verbose_name = "Resposta"
        verbose_name_plural = "Respostas"

    def __str__(self):
        return f"Resposta - {self.question}"


class CriterionAssessment(models.Model):
    """modelo que representa uma avaliação de um critério de uma resposta,
    com resposta, critério, se o critério foi atendido e data de avaliação"""

    answer = models.ForeignKey(
        Answer,
        on_delete=models.CASCADE,
        related_name="assessments",
    )

    criterion = models.ForeignKey(
        "interviews.EvaluationCriterion",
        on_delete=models.PROTECT,
        related_name="assessments",
    )

    met = models.BooleanField(default=False)

    evaluated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["answer", "criterion"],
                name="uniq_assess_answer_criterion",
            )
        ]
        verbose_name = "Avaliação de critério"
        verbose_name_plural = "Avaliações de critérios"

    def __str__(self):
        return f"{self.criterion.description}: {self.met}"