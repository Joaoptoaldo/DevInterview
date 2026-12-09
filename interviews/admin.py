from django.contrib import admin

from .forms import InterviewForm, QuestionInlineFormSet
from .models import (
    EvaluationCriterion,
    Interview,
    Question,
)


class QuestionInline(admin.TabularInline):
    """inline para exibir perguntas relacionadas a uma entrevista"""
    model = Question
    formset = QuestionInlineFormSet
    extra = 1
    fields = ("position", "topic", "statement", "reference_answer")
    ordering = ("position",)
    show_change_link = True


class EvaluationCriterionInline(admin.TabularInline):
    """inline para exibir critérios de avaliação relacionados a uma pergunta"""
    model = EvaluationCriterion
    extra = 1
    fields = ("position", "description")
    ordering = ("position",)


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    """admin para gerenciar entrevistas"""
    list_display = (
        "title",
        "area",
        "difficulty",
        "estimated_minutes",
        "is_published",
    )

    list_filter = ("difficulty", "area", "is_published")

    search_fields = ("title", "description", "area")

    form = InterviewForm

    ordering = ("title",)

    inlines = [QuestionInline]

    def get_form(self, request, obj=None, change=False, **kwargs):
        form_class = super().get_form(request, obj, change=change, **kwargs)

        class AdminInterviewForm(form_class):
            def __init__(self, *args, **form_kwargs):
                super().__init__(
                    *args,
                    validate_publication=False,
                    **form_kwargs,
                )

        return AdminInterviewForm


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    """admin para gerenciar perguntas"""
    list_display = ("interview", "position", "topic")

    list_filter = ("interview",)

    search_fields = (
        "statement",
        "topic",
        "interview__title",
    )

    ordering = ("interview", "position")

    inlines = [EvaluationCriterionInline]


@admin.register(EvaluationCriterion)
class EvaluationCriterionAdmin(admin.ModelAdmin):
    """admin para gerenciar critérios de avaliação"""
    list_display = ("description", "question", "position")

    list_filter = ("question__interview",)

    search_fields = (
        "description",
        "question__statement",
        "question__interview__title",
    )

    ordering = ("question__interview", "question__position", "position")