from django import forms
from django.utils.text import slugify

from .models import (
    EvaluationCriterion,
    Interview,
    Question,
)


class BootstrapModelForm(forms.ModelForm):
    """formulário base para adicionar classes CSS
    do Bootstrap aos campos do formulário"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, form_field in self.fields.items():
            widget = form_field.widget

            if isinstance(widget, forms.CheckboxInput):
                css_class = "form-check-input"
            elif isinstance(widget, (forms.Select, forms.SelectMultiple)):
                css_class = "form-select"
            else:
                css_class = "form-control"

            # Preserva classes CSS previamente configuradas.
            existing_classes = widget.attrs.get("class", "").split()

            if css_class not in existing_classes:
                existing_classes.append(css_class)

            widget.attrs["class"] = " ".join(existing_classes)

            # Associa o campo aos textos auxiliares e de erro.
            bound_field = self[name]
            described_by = widget.attrs.get(
                "aria-describedby", ""
            ).split()

            if bound_field.auto_id:
                if form_field.help_text:
                    described_by.append(
                        f"{bound_field.auto_id}_helptext"
                    )

                described_by.append(
                    f"{bound_field.auto_id}_errors"
                )

            if described_by:
                widget.attrs["aria-describedby"] = " ".join(
                    dict.fromkeys(described_by)
                )


def validate_interview_publication(questions):
    """Valida se as perguntas da entrevista permitem sua publicação."""
    questions = list(questions)

    if not questions:
        raise forms.ValidationError(
            "Não é possível publicar uma entrevista sem perguntas cadastradas."
        )

    persisted_ids = [
        question.pk
        for question in questions
        if question.pk is not None
    ]

    questions_with_criteria = set()
    if persisted_ids:
        questions_with_criteria = set(
            EvaluationCriterion.objects.filter(
                question_id__in=persisted_ids
            ).values_list("question_id", flat=True)
        )

    has_question_without_criteria = any(
        question.pk is None or question.pk not in questions_with_criteria
        for question in questions
    )

    if has_question_without_criteria:
        raise forms.ValidationError(
            "Não é possível publicar uma entrevista com perguntas "
            "sem critérios de avaliação."
        )


class InterviewForm(BootstrapModelForm):
    """formulário para criar ou editar uma entrevista,
    com validação de slug único e requisitos de publicação"""

    slug = forms.SlugField(
        label="Identificador da URL",
        required=False,
        help_text="Deixe vazio para gerar automaticamente a partir do título."
    )

    def __init__(self, *args, validate_publication=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.validate_publication = validate_publication

    class Meta:
        model = Interview
        fields = [
            "title",
            "slug",
            "description",
            "area",
            "difficulty",
            "estimated_minutes",
            "is_published",
        ]

        labels = {
            "title": "Título",
            "description": "Descrição",
            "area": "Área",
            "difficulty": "Dificuldade",
            "estimated_minutes": "Tempo estimado (minutos)",
            "is_published": "Publicar entrevista",
        }

        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_slug(self):
        slug = self.cleaned_data.get("slug")
        generated = not slug

        if generated:
            slug = slugify(self.cleaned_data.get("title", ""))

        if not slug:
            raise forms.ValidationError(
                "Não foi possível gerar um identificador para a entrevista."
            )

        queryset = Interview.objects.filter(slug=slug)

        if self.instance.pk:
            queryset = queryset.exclude(pk=self.instance.pk)

        if queryset.exists() and generated:
            base_slug = slug
            counter = 2

            while queryset.model.objects.filter(
                slug=f"{base_slug}-{counter}"
            ).exclude(pk=self.instance.pk or None).exists():
                counter += 1

            slug = f"{base_slug}-{counter}"

        elif queryset.exists():
            raise forms.ValidationError(
                "Este identificador já está sendo utilizado."
            )

        return slug

    def clean(self):
        cleaned_data = super().clean()

        if self.validate_publication and cleaned_data.get("is_published"):
            questions = (
                self.instance.questions.all()
                if self.instance.pk
                else []
            )

            try:
                validate_interview_publication(questions)
            except forms.ValidationError as error:
                self.add_error("is_published", error)

        return cleaned_data


class QuestionInlineFormSet(forms.BaseInlineFormSet):
    """Formset inline para validar publicação considerando perguntas do Admin."""

    def clean(self):
        super().clean()

        if not self.instance.is_published or any(self.errors):
            return

        questions = [
            inline_form.instance
            for inline_form in self.forms
            if inline_form.cleaned_data
            and not inline_form.cleaned_data.get("DELETE", False)
        ]

        validate_interview_publication(questions)


class QuestionForm(BootstrapModelForm):
    """formulário para criar ou editar uma pergunta de uma entrevista,
    com validação de posição única dentro da entrevista"""

    def __init__(self, *args, interview=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.interview = (
            interview
            or getattr(self.instance, "interview", None)
        )

    class Meta:
        model = Question
        fields = [
            "statement",
            "topic",
            "position",
            "reference_answer",
        ]

        labels = {
            "statement": "Enunciado da pergunta",
            "topic": "Tópico (opcional)",
            "position": "Posição",
            "reference_answer": "Resposta de referência",
        }

        widgets = {
            "statement": forms.Textarea(attrs={"rows": 4}),
            "reference_answer": forms.Textarea(attrs={"rows": 5}),
        }

    def clean_position(self):
        position = self.cleaned_data.get("position")

        if self.interview and position:
            queryset = Question.objects.filter(
                interview=self.interview,
                position=position,
            )

            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise forms.ValidationError(
                    "Já existe uma pergunta nesta posição."
                )

        return position


class EvaluationCriterionForm(BootstrapModelForm):
    """formulário para criar ou editar um critério de avaliação de uma pergunta,
    com validação de posição única dentro da pergunta"""

    def __init__(self, *args, question=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.question = (
            question
            or getattr(self.instance, "question", None)
        )

    class Meta:
        model = EvaluationCriterion
        fields = [
            "description",
            "position",
        ]

        labels = {
            "description": "Descrição do critério",
            "position": "Posição",
        }

    def clean_position(self):
        position = self.cleaned_data.get("position")

        if self.question and position:
            queryset = EvaluationCriterion.objects.filter(
                question=self.question,
                position=position,
            )

            if self.instance.pk:
                queryset = queryset.exclude(pk=self.instance.pk)

            if queryset.exists():
                raise forms.ValidationError(
                    "Já existe um critério nesta posição."
                )

        return position