from django import forms

from .models import Answer


class AnswerForm(forms.ModelForm):
    """formulário para enviar uma resposta a uma pergunta em uma sessão de entrevista"""

    class Meta:
        model = Answer
        fields = ["response"]

        widgets = {
            "response": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 8,
                "placeholder": "Escreva sua resposta aqui...",
            }),
        }

        labels = {
            "response": "Sua resposta",
        }

    def clean_response(self):
        response = self.cleaned_data["response"].strip()

        if not response:
            raise forms.ValidationError(
                "A resposta não pode estar vazia."
            )

        return response


class CriterionAssessmentForm(forms.Form):
    """formulário para avaliação de critérios de uma pergunta em uma sessão de entrevista"""

    def __init__(
        self,
        *args,
        criteria,
        assessments=None,
        **kwargs
    ):
        super().__init__(*args, **kwargs)

        existing = {
            assessment.criterion_id: assessment.met
            for assessment in (assessments or [])
        }

        self.criteria = list(criteria)

        for criterion in self.criteria:

            field_name = f"criterion_{criterion.pk}"

            self.fields[field_name] = forms.BooleanField(
                label=criterion.description,
                required=False,
                initial=existing.get(criterion.pk, False),
                widget=forms.CheckboxInput(
                    attrs={"class": "form-check-input"}
                ),
            )

    def get_evaluations(self):

        return {
            int(field_name.removeprefix("criterion_")): value
            for field_name, value in self.cleaned_data.items()
            if field_name.startswith("criterion_")
        }