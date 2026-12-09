from django.contrib import admin

from .models import (
    Answer,
    CriterionAssessment,
    InterviewSession,
)


# Os registros de execução ficam disponíveis para consulta,
# mas não podem ser alterados manualmente pelo administrador

@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    """admin para gerenciar sessões de entrevista"""
    list_display = (
        "id",
        "user",
        "interview",
        "status",
        "started_at",
        "completed_at",
    )

    list_filter = ("status", "interview")

    search_fields = ("user__username", "interview__title")

    readonly_fields = (
        "id",
        "user",
        "interview",
        "status",
        "started_at",
        "completed_at",
    )

    ordering = ("-started_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    """admin para gerenciar respostas de perguntas em sessões de entrevista"""
    list_display = ("session", "question", "updated_at")

    list_filter = ("session__status", "question__interview")

    search_fields = (
        "response",
        "question__statement",
        "session__user__username",
    )

    readonly_fields = (
        "session",
        "question",
        "response",
        "created_at",
        "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CriterionAssessment)
class CriterionAssessmentAdmin(admin.ModelAdmin):
    """admin para gerenciar avaliações de critérios em respostas de perguntas"""
    list_display = ("answer", "criterion", "met", "evaluated_at")

    list_filter = ("met", "criterion__question__interview")

    search_fields = (
        "criterion__description",
        "answer__session__user__username",
    )

    readonly_fields = (
        "answer",
        "criterion",
        "met",
        "evaluated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False