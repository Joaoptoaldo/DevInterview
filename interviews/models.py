from django.db import models
from django.core.validators import MinValueValidator


class Interview(models.Model):
    """modelo que representa uma entrevista, com título, descrição,
    área, dificuldade, tempo estimado e status de publicação"""

    class Difficulty(models.TextChoices):
        BEGINNER = "BEGINNER", "Iniciante"
        INTERMEDIATE = "INTERMEDIATE", "Intermediário"
        ADVANCED = "ADVANCED", "Avançado"

    title = models.CharField(max_length=150)

    slug = models.SlugField(
        max_length=170,
        unique=True,
    )

    description = models.TextField()

    area = models.CharField(max_length=80)

    difficulty = models.CharField(
        max_length=15,
        choices=Difficulty.choices,
        default=Difficulty.INTERMEDIATE,
    )

    estimated_minutes = models.PositiveSmallIntegerField(
        default=20,
        validators=[MinValueValidator(1)],
    )

    is_published = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "Entrevista"
        verbose_name_plural = "Entrevistas"

    def __str__(self):
        return self.title


class Question(models.Model):
    """modelo que representa uma pergunta de uma entrevista,
    com enunciado, resposta de referência, tópico e posição"""

    interview = models.ForeignKey(
        Interview,
        on_delete=models.CASCADE,
        related_name="questions",
    )

    statement = models.TextField()

    reference_answer = models.TextField()

    topic = models.CharField(
        max_length=100,
        blank=True,
    )

    position = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
    )

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["interview", "position"],
                name="uniq_question_pos_interview",
            )
        ]
        verbose_name = "Pergunta"
        verbose_name_plural = "Perguntas"

    def __str__(self):
        return f"{self.interview.title} - Pergunta {self.position}"


class EvaluationCriterion(models.Model):
    """modelo que representa um critério de avaliação de uma pergunta,
    com descrição e posição"""

    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name="criteria",
    )

    description = models.CharField(max_length=255)

    position = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)],
    )

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(
                fields=["question", "position"],
                name="uniq_criterion_pos_question",
            )
        ]
        verbose_name = "Critério de avaliação"
        verbose_name_plural = "Critérios de avaliação"

    def __str__(self):
        return self.description