from importlib import import_module
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.db.models import AutoField
from django.template.loader import render_to_string
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from interviews.forms import (
    EvaluationCriterionForm,
    InterviewForm,
    QuestionForm,
)
from interviews.models import (
    Interview,
    Question,
    EvaluationCriterion,
)
from practice.models import (
    InterviewSession,
    Answer,
)


User = get_user_model()


class BootstrapModelFormAccessibilityTests(SimpleTestCase):

    def setUp(self):
        self.forms = [
            InterviewForm(validate_publication=False),
            QuestionForm(),
            EvaluationCriterionForm(),
        ]

    def test_each_field_references_its_own_error_container(self):
        for form in self.forms:
            for field in form:
                error_id = f"{field.auto_id}_errors"
                described_by = field.field.widget.attrs[
                    "aria-describedby"
                ].split()

                self.assertIn(error_id, described_by)

                rendered_field = render_to_string(
                    "interviews/management/_form_field.html",
                    {"field": field},
                )
                self.assertIn(f'id="{error_id}"', rendered_field)

    def test_field_errors_are_associated_with_their_error_container(self):
        form = InterviewForm(
            data={
                "title": "",
                "slug": "",
                "description": "",
                "area": "",
                "difficulty": "",
                "estimated_minutes": "",
            },
            validate_publication=False,
        )

        self.assertFalse(form.is_valid())

        for field_name in ("title", "slug"):
            field = form[field_name]
            error_id = f"{field.auto_id}_errors"
            described_by = field.field.widget.attrs[
                "aria-describedby"
            ].split()
            rendered_field = render_to_string(
                "interviews/management/_form_field.html",
                {"field": field},
            )

            self.assertTrue(field.errors)
            self.assertIn(error_id, described_by)
            self.assertIn(f'id="{error_id}"', rendered_field)

    def test_fields_without_errors_reference_existing_ids(self):
        for form in self.forms:
            for field in form:
                self.assertFalse(field.errors)

                described_by = field.field.widget.attrs[
                    "aria-describedby"
                ].split()
                rendered_field = render_to_string(
                    "interviews/management/_form_field.html",
                    {"field": field},
                )

                for referenced_id in described_by:
                    self.assertIn(
                        f'id="{referenced_id}"',
                        rendered_field,
                    )

        slug_field = self.forms[0]["slug"]
        help_id = f"{slug_field.auto_id}_helptext"
        self.assertIn(
            help_id,
            slug_field.field.widget.attrs["aria-describedby"].split(),
        )


class InterviewSequenceResetMigrationTests(SimpleTestCase):

    def test_reset_sequences_uses_auto_increment_models_and_executes_sql(self):
        reset_sequences = import_module(
            "interviews.migrations.0003_reset_sequences"
        ).reset_sequences
        expected_models = [
            Interview,
            Question,
            EvaluationCriterion,
        ]
        model_lookup = {
            ("interviews", "Interview"): Interview,
            ("interviews", "Question"): Question,
            ("interviews", "EvaluationCriterion"): EvaluationCriterion,
        }
        historical_apps = Mock()
        historical_apps.get_model.side_effect = (
            lambda app_label, model_name: model_lookup[
                (app_label, model_name)
            ]
        )

        schema_editor = Mock()
        statements = ["RESET SEQUENCE interview", "RESET SEQUENCE question"]
        schema_editor.connection.ops.sequence_reset_sql.return_value = (
            statements
        )

        reset_sequences(historical_apps, schema_editor)

        historical_apps.get_model.assert_has_calls([
            call("interviews", "Interview"),
            call("interviews", "Question"),
            call("interviews", "EvaluationCriterion"),
        ])
        self.assertEqual(historical_apps.get_model.call_count, 3)
        schema_editor.connection.ops.sequence_reset_sql.assert_called_once()
        self.assertEqual(
            schema_editor.connection.ops.sequence_reset_sql.call_args.args[1],
            expected_models,
        )
        self.assertTrue(
            all(
                isinstance(model._meta.pk, AutoField)
                for model in expected_models
            )
        )
        self.assertEqual(
            schema_editor.execute.call_args_list,
            [call(statement) for statement in statements],
        )


class InterviewViewTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="usuario",
            password="SenhaTeste123!",
        )

        self.other_user = User.objects.create_user(
            username="outro_usuario",
            password="SenhaTeste123!",
        )

        self.staff_user = User.objects.create_user(
            username="administrador",
            password="SenhaTeste123!",
            is_staff=True,
        )

        self.interview = Interview.objects.create(
            title="Fundamentos de Back-end",
            slug="fundamentos-backend",
            description="Entrevista de teste.",
            area="Desenvolvimento Back-end",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=20,
            is_published=True,
        )

        self.question = Question.objects.create(
            interview=self.interview,
            statement="O que é uma API REST?",
            reference_answer="Uma interface baseada nos princípios REST.",
            topic="APIs",
            position=1,
        )

        self.question_two = Question.objects.create(
            interview=self.interview,
            statement="O que é HTTP?",
            reference_answer="Um protocolo de comunicação.",
            topic="HTTP",
            position=2,
        )

        self.criterion = EvaluationCriterion.objects.create(
            question=self.question,
            description="Identifica o conceito de API.",
            position=1,
        )

        EvaluationCriterion.objects.create(
            question=self.question,
            description="Explica os princípios REST.",
            position=2,
        )

    # ------------------------------------------
    # Catálogo
    # ------------------------------------------

    def test_catalog_paginates_interviews_and_handles_invalid_pages(self):
        for index in range(10):
            Interview.objects.create(
                title=f"Entrevista {index:02d}",
                slug=f"entrevista-{index:02d}",
                description="Entrevista de teste.",
                area="Backend",
                difficulty=Interview.Difficulty.BEGINNER,
                estimated_minutes=15,
                is_published=True,
            )

        url = reverse("interviews:interview_list")

        # Primeira página: 9 entrevistas.
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["interviews"]), 9)
        self.assertEqual(response.context["total_interviews"], 11)
        self.assertEqual(response.context["page_obj"].number, 1)
        self.assertEqual(response.context["page_obj"].paginator.num_pages, 2)

        first_page_titles = [
            interview.title
            for interview in response.context["interviews"]
        ]

        # Segunda página: 2 entrevistas.
        response = self.client.get(url, {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["interviews"]), 2)
        self.assertEqual(response.context["page_obj"].number, 2)

        second_page_titles = [
            interview.title
            for interview in response.context["interviews"]
        ]

        # A ordenação alfabética deve permanecer entre as páginas.
        all_titles = first_page_titles + second_page_titles
        self.assertEqual(all_titles, sorted(all_titles))

        # Página inválida deve retornar à primeira página.
        response = self.client.get(url, {"page": "invalida"})
        self.assertEqual(response.context["page_obj"].number, 1)

        # Página fora do intervalo deve retornar à última página.
        response = self.client.get(url, {"page": 999})
        self.assertEqual(response.context["page_obj"].number, 2)

    def test_catalog_only_displays_published_interviews(self):
        Interview.objects.create(
            title="Entrevista não publicada",
            slug="entrevista-nao-publicada",
            description="Rascunho.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=False,
        )

        response = self.client.get(
            reverse("interviews:interview_list")
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Fundamentos de Back-end")
        self.assertNotContains(response, "Entrevista não publicada")

    # ------------------------------------------
    # Gerenciamento administrativo
    # ------------------------------------------

    def test_regular_user_cannot_access_management(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("interviews:manage_interview_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_staff_user_can_access_management(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(
            reverse("interviews:manage_interview_list")
        )

        self.assertEqual(response.status_code, 200)

    def test_staff_user_can_create_interview(self):
        self.client.force_login(self.staff_user)

        response = self.client.post(
            reverse("interviews:manage_interview_create"),
            {
                "title": "Entrevista de Django",
                "slug": "",
                "description": "Avaliação de conhecimentos Django.",
                "area": "Desenvolvimento Back-end",
                "difficulty": Interview.Difficulty.INTERMEDIATE,
                "estimated_minutes": 30,
            },
        )

        self.assertEqual(response.status_code, 302)

        interview = Interview.objects.get(
            title="Entrevista de Django"
        )

        self.assertEqual(interview.slug, "entrevista-de-django")
        self.assertFalse(interview.is_published)

    def test_forms_reject_preexisting_slug_and_positions(self):
        interview_form = InterviewForm(
            data={
                "title": "Outra entrevista",
                "slug": self.interview.slug,
                "description": "Descrição.",
                "area": "Back-end",
                "difficulty": Interview.Difficulty.BEGINNER,
                "estimated_minutes": 20,
            },
            validate_publication=False,
        )
        question_form = QuestionForm(
            data={
                "statement": "Pergunta duplicada?",
                "reference_answer": "Resposta.",
                "topic": "Teste",
                "position": self.question.position,
            },
            interview=self.interview,
        )
        criterion_form = EvaluationCriterionForm(
            data={
                "description": "Critério duplicado.",
                "position": self.criterion.position,
            },
            question=self.question,
        )

        self.assertFalse(interview_form.is_valid())
        self.assertIn("slug", interview_form.errors)
        self.assertFalse(question_form.is_valid())
        self.assertIn("position", question_form.errors)
        self.assertFalse(criterion_form.is_valid())
        self.assertIn("position", criterion_form.errors)

    def test_integrity_errors_for_interview_slug_are_validation_errors(self):
        self.client.force_login(self.staff_user)
        other_interview = Interview.objects.create(
            title="Outra entrevista",
            slug="outra-entrevista",
            description="Descrição.",
            area="Back-end",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=20,
        )
        payload = {
            "title": "Entrevista duplicada",
            "slug": self.interview.slug,
            "description": "Descrição.",
            "area": "Back-end",
            "difficulty": Interview.Difficulty.BEGINNER,
            "estimated_minutes": 20,
        }

        with (
            patch(
                "interviews.forms.InterviewForm.clean_slug",
                return_value=self.interview.slug,
            ),
            patch.object(Interview, "validate_unique", return_value=None),
        ):
            create_response = self.client.post(
                reverse("interviews:manage_interview_create"),
                payload,
            )
            self.assertEqual(create_response.status_code, 200)
            self.assertIn(
                "slug",
                create_response.context["form"].errors,
            )
            self.assertTrue(
                Interview.objects.filter(pk=self.interview.pk).exists()
            )
            self.assertFalse(
                Interview.objects.filter(
                    title="Entrevista duplicada",
                ).exists()
            )

            update_payload = {
                **payload,
                "title": other_interview.title,
                "slug": self.interview.slug,
            }
            update_response = self.client.post(
                reverse(
                    "interviews:manage_interview_update",
                    args=[other_interview.pk],
                ),
                update_payload,
            )

        self.assertEqual(update_response.status_code, 200)
        self.assertIn("slug", update_response.context["form"].errors)
        self.interview.refresh_from_db()
        other_interview.refresh_from_db()
        self.assertEqual(self.interview.slug, "fundamentos-backend")
        self.assertEqual(other_interview.slug, "outra-entrevista")

    def test_unrelated_constraint_error_is_not_converted_to_slug_conflict(self):
        self.client.force_login(self.staff_user)
        integrity_error = IntegrityError("Unique violation")
        driver_error = Exception("Unique violation")
        driver_error.diag = SimpleNamespace(
            constraint_name="unrelated_unique_constraint",
        )
        integrity_error.__cause__ = driver_error

        with (
            patch(
                "interviews.forms.InterviewForm.clean_slug",
                return_value=self.interview.slug,
            ),
            patch.object(Interview, "validate_unique", return_value=None),
            patch.object(Interview, "save", side_effect=integrity_error),
        ):
            with self.assertRaises(IntegrityError):
                self.client.post(
                    reverse("interviews:manage_interview_create"),
                    {
                        "title": "Entrevista duplicada",
                        "slug": self.interview.slug,
                        "description": "Descrição.",
                        "area": "Back-end",
                        "difficulty": Interview.Difficulty.BEGINNER,
                        "estimated_minutes": 20,
                    },
                )

        self.assertTrue(
            Interview.objects.filter(slug=self.interview.slug).exists()
        )

    def test_expected_constraint_diagnostic_is_converted_to_slug_conflict(self):
        self.client.force_login(self.staff_user)
        integrity_error = IntegrityError("Unique violation")
        driver_error = Exception("Unique violation")
        driver_error.diag = SimpleNamespace(
            constraint_name="interviews_interview_slug_key",
        )
        integrity_error.__cause__ = driver_error

        with (
            patch(
                "interviews.forms.InterviewForm.clean_slug",
                return_value=self.interview.slug,
            ),
            patch.object(Interview, "validate_unique", return_value=None),
            patch.object(Interview, "save", side_effect=integrity_error),
        ):
            response = self.client.post(
                reverse("interviews:manage_interview_create"),
                {
                    "title": "Entrevista duplicada",
                    "slug": self.interview.slug,
                    "description": "Descrição.",
                    "area": "Back-end",
                    "difficulty": Interview.Difficulty.BEGINNER,
                    "estimated_minutes": 20,
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("slug", response.context["form"].errors)

    def test_unidentified_integrity_error_is_not_converted_to_slug_conflict(self):
        self.client.force_login(self.staff_user)
        integrity_error = IntegrityError("Integrity violation")

        with (
            patch(
                "interviews.forms.InterviewForm.clean_slug",
                return_value=self.interview.slug,
            ),
            patch.object(Interview, "validate_unique", return_value=None),
            patch.object(Interview, "save", side_effect=integrity_error),
        ):
            with self.assertRaises(IntegrityError):
                self.client.post(
                    reverse("interviews:manage_interview_create"),
                    {
                        "title": "Entrevista duplicada",
                        "slug": self.interview.slug,
                        "description": "Descrição.",
                        "area": "Back-end",
                        "difficulty": Interview.Difficulty.BEGINNER,
                        "estimated_minutes": 20,
                    },
                )

        self.assertTrue(
            Interview.objects.filter(slug=self.interview.slug).exists()
        )

    def test_integrity_errors_for_question_position_are_validation_errors(self):
        self.client.force_login(self.staff_user)
        payload = {
            "statement": "Pergunta duplicada?",
            "reference_answer": "Resposta.",
            "topic": "Teste",
            "position": self.question.position,
        }

        with (
            patch(
                "interviews.forms.QuestionForm.clean_position",
                return_value=self.question.position,
            ),
            patch.object(Question, "validate_constraints", return_value=None),
        ):
            create_response = self.client.post(
                reverse(
                    "interviews:manage_question_create",
                    args=[self.interview.pk],
                ),
                payload,
            )
            self.assertEqual(create_response.status_code, 200)
            self.assertIn(
                "position",
                create_response.context["form"].errors,
            )
            self.assertEqual(self.interview.questions.count(), 2)

            update_response = self.client.post(
                reverse(
                    "interviews:manage_question_update",
                    args=[self.interview.pk, self.question_two.pk],
                ),
                {
                    **payload,
                    "statement": self.question_two.statement,
                },
            )

        self.assertEqual(update_response.status_code, 200)
        self.assertIn("position", update_response.context["form"].errors)
        self.question.refresh_from_db()
        self.question_two.refresh_from_db()
        self.assertEqual(self.question.position, 1)
        self.assertEqual(self.question_two.position, 2)

    def test_integrity_errors_for_criterion_position_are_validation_errors(self):
        self.client.force_login(self.staff_user)
        second_criterion = self.question.criteria.get(position=2)
        payload = {
            "description": "Critério duplicado.",
            "position": self.criterion.position,
        }

        with (
            patch(
                "interviews.forms.EvaluationCriterionForm.clean_position",
                return_value=self.criterion.position,
            ),
            patch.object(
                EvaluationCriterion,
                "validate_constraints",
                return_value=None,
            ),
        ):
            create_response = self.client.post(
                reverse(
                    "interviews:manage_criterion_create",
                    args=[self.interview.pk, self.question.pk],
                ),
                payload,
            )
            self.assertEqual(create_response.status_code, 200)
            self.assertIn(
                "position",
                create_response.context["form"].errors,
            )
            self.assertEqual(self.question.criteria.count(), 2)

            update_response = self.client.post(
                reverse(
                    "interviews:manage_criterion_update",
                    args=[
                        self.interview.pk,
                        self.question.pk,
                        second_criterion.pk,
                    ],
                ),
                {
                    **payload,
                    "description": second_criterion.description,
                },
            )

        self.assertEqual(update_response.status_code, 200)
        self.assertIn("position", update_response.context["form"].errors)
        self.criterion.refresh_from_db()
        second_criterion.refresh_from_db()
        self.assertEqual(self.criterion.position, 1)
        self.assertEqual(second_criterion.position, 2)

    # ------------------------------------------
    # Exclusões
    # ------------------------------------------

    def test_delete_views_only_allow_get_and_post(self):
        self.client.force_login(self.staff_user)

        interview = Interview.objects.create(
            title="Entrevista para Excluir",
            slug="entrevista-para-excluir",
            description="Teste.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        question = Question.objects.create(
            interview=interview,
            statement="Pergunta de teste?",
            reference_answer="Resposta.",
            position=1,
        )

        criterion = EvaluationCriterion.objects.create(
            question=question,
            description="Critério de teste",
            position=1,
        )

        delete_urls = [
            (
                "interviews:manage_interview_delete",
                {"interview_id": interview.pk},
            ),
            (
                "interviews:manage_question_delete",
                {
                    "interview_id": interview.pk,
                    "question_id": question.pk,
                },
            ),
            (
                "interviews:manage_criterion_delete",
                {
                    "interview_id": interview.pk,
                    "question_id": question.pk,
                    "criterion_id": criterion.pk,
                },
            ),
        ]

        for url_name, kwargs in delete_urls:
            response = self.client.get(
                reverse(url_name, kwargs=kwargs)
            )

            self.assertEqual(
                response.status_code,
                200,
                f"GET {url_name} deve retornar 200",
            )

        response = self.client.post(
            reverse(
                "interviews:manage_interview_delete",
                kwargs={"interview_id": interview.pk},
            )
        )

        self.assertEqual(
            response.status_code,
            302,
            "POST manage_interview_delete deve redirecionar",
        )

        interview_two = Interview.objects.create(
            title="Entrevista para Excluir 2",
            slug="entrevista-para-excluir-2",
            description="Teste.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        question_two = Question.objects.create(
            interview=interview_two,
            statement="Pergunta de teste 2?",
            reference_answer="Resposta.",
            position=1,
        )

        EvaluationCriterion.objects.create(
            question=question_two,
            description="Critério de teste 2",
            position=1,
        )

        response = self.client.post(
            reverse(
                "interviews:manage_question_delete",
                kwargs={
                    "interview_id": interview_two.pk,
                    "question_id": question_two.pk,
                },
            )
        )

        self.assertEqual(
            response.status_code,
            302,
            "POST manage_question_delete deve redirecionar",
        )

        interview_three = Interview.objects.create(
            title="Entrevista para Excluir 3",
            slug="entrevista-para-excluir-3",
            description="Teste.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        question_three = Question.objects.create(
            interview=interview_three,
            statement="Pergunta de teste 3?",
            reference_answer="Resposta.",
            position=1,
        )

        criterion_three = EvaluationCriterion.objects.create(
            question=question_three,
            description="Critério de teste 3",
            position=1,
        )

        response = self.client.post(
            reverse(
                "interviews:manage_criterion_delete",
                kwargs={
                    "interview_id": interview_three.pk,
                    "question_id": question_three.pk,
                    "criterion_id": criterion_three.pk,
                },
            )
        )

        self.assertEqual(
            response.status_code,
            302,
            "POST manage_criterion_delete deve redirecionar",
        )

    def test_delete_views_reject_unsafe_methods(self):
        self.client.force_login(self.staff_user)

        interview = Interview.objects.create(
            title="Entrevista Teste Métodos",
            slug="entrevista-teste-metodos",
            description="Teste.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        question = Question.objects.create(
            interview=interview,
            statement="Pergunta?",
            reference_answer="Resposta.",
            position=1,
        )

        criterion = EvaluationCriterion.objects.create(
            question=question,
            description="Critério",
            position=1,
        )

        delete_urls = [
            (
                "interviews:manage_interview_delete",
                {"interview_id": interview.pk},
            ),
            (
                "interviews:manage_question_delete",
                {
                    "interview_id": interview.pk,
                    "question_id": question.pk,
                },
            ),
            (
                "interviews:manage_criterion_delete",
                {
                    "interview_id": interview.pk,
                    "question_id": question.pk,
                    "criterion_id": criterion.pk,
                },
            ),
        ]

        for url_name, kwargs in delete_urls:
            for method in ["put", "patch", "delete", "head", "options", "trace"]:
                client_method = getattr(self.client, method)
                response = client_method(
                    reverse(url_name, kwargs=kwargs)
                )

                self.assertEqual(
                    response.status_code,
                    405,
                    f"{method.upper()} {url_name} deve retornar 405",
                )

    def test_delete_handles_protected_error(self):
        self.client.force_login(self.staff_user)

        interview = Interview.objects.create(
            title="Entrevista Protegida",
            slug="entrevista-protegida",
            description="Teste.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        question = Question.objects.create(
            interview=interview,
            statement="Pergunta protegida?",
            reference_answer="Resposta.",
            position=1,
        )

        session = InterviewSession.objects.create(
            user=self.staff_user,
            interview=interview,
        )

        Answer.objects.create(
            session=session,
            question=question,
            response="Resposta de teste.",
        )

        url = reverse(
            "interviews:manage_question_delete",
            kwargs={
                "interview_id": interview.pk,
                "question_id": question.pk,
            },
        )

        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

        response = self.client.post(url)
        self.assertEqual(response.status_code, 302)

        messages = list(response.wsgi_request._messages)

        self.assertTrue(
            any("histórico associado" in str(message) for message in messages)
        )

        self.assertTrue(
            Question.objects.filter(pk=question.pk).exists()
        )

    # ------------------------------------------
    # Permissões administrativas
    # ------------------------------------------

    def test_staff_required_rejects_inactive_user(self):
        inactive_user = User.objects.create_user(
            username="inativo",
            password="SenhaTeste123!",
            is_staff=True,
            is_active=False,
        )

        self.client.force_login(inactive_user)

        response = self.client.get(
            reverse("interviews:manage_interview_list")
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn("/entrar/", response.url)

    def test_staff_required_rejects_non_staff(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("interviews:manage_interview_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_staff_required_allows_active_staff(self):
        self.client.force_login(self.staff_user)

        response = self.client.get(
            reverse("interviews:manage_interview_list")
        )

        self.assertEqual(response.status_code, 200)


class InterviewPublicationTests(TestCase):

    def setUp(self):
        self.staff_user = User.objects.create_user(
            username="gerente",
            password="SenhaTeste123!",
            is_staff=True,
        )
        self.superuser = User.objects.create_superuser(
            username="superadmin",
            email="admin@teste.com",
            password="SenhaTeste123!",
        )

    def _create_interview(self, *, title="Entrevista Teste", slug="entrevista-teste", is_published=False):
        return Interview.objects.create(
            title=title,
            slug=slug,
            description="Descrição de teste.",
            area="Back-end",
            difficulty=Interview.Difficulty.INTERMEDIATE,
            estimated_minutes=25,
            is_published=is_published,
        )

    def _create_question(self, interview, *, position=1, with_criterion=False):
        question = Question.objects.create(
            interview=interview,
            statement=f"Pergunta {position}?",
            reference_answer="Resposta de referência.",
            topic="Geral",
            position=position,
        )
        if with_criterion:
            EvaluationCriterion.objects.create(
                question=question,
                description=f"Critério da pergunta {position}",
                position=1,
            )
        return question

    def _management_payload(self, interview=None, *, is_published=False):
        data = {
            "title": interview.title if interview else "Nova Entrevista",
            "slug": interview.slug if interview else "",
            "description": interview.description if interview else "Descrição.",
            "area": interview.area if interview else "Back-end",
            "difficulty": (
                interview.difficulty
                if interview
                else Interview.Difficulty.BEGINNER
            ),
            "estimated_minutes": interview.estimated_minutes if interview else 20,
        }
        if is_published:
            data["is_published"] = "on"
        return data

    def _admin_payload(
        self,
        interview=None,
        *,
        is_published=False,
        extra_questions=None,
        delete_question_ids=None,
    ):
        data = self._management_payload(interview, is_published=is_published)
        existing_questions = (
            list(interview.questions.order_by("position"))
            if interview
            else []
        )
        extra_questions = extra_questions or []
        delete_question_ids = set(delete_question_ids or [])

        total_forms = len(existing_questions) + len(extra_questions)
        data.update(
            {
                "questions-TOTAL_FORMS": str(total_forms),
                "questions-INITIAL_FORMS": str(len(existing_questions)),
                "questions-MIN_NUM_FORMS": "0",
                "questions-MAX_NUM_FORMS": "1000",
            }
        )

        for idx, question in enumerate(existing_questions):
            data.update(
                {
                    f"questions-{idx}-id": str(question.pk),
                    f"questions-{idx}-interview": str(interview.pk),
                    f"questions-{idx}-position": str(question.position),
                    f"questions-{idx}-topic": question.topic,
                    f"questions-{idx}-statement": question.statement,
                    f"questions-{idx}-reference_answer": question.reference_answer,
                }
            )
            if question.pk in delete_question_ids:
                data[f"questions-{idx}-DELETE"] = "on"

        offset = len(existing_questions)
        for idx, q_data in enumerate(extra_questions):
            form_idx = offset + idx
            data.update(
                {
                    f"questions-{form_idx}-id": "",
                    f"questions-{form_idx}-interview": (
                        str(interview.pk) if interview else ""
                    ),
                    f"questions-{form_idx}-position": str(q_data["position"]),
                    f"questions-{form_idx}-topic": q_data.get("topic", ""),
                    f"questions-{form_idx}-statement": q_data["statement"],
                    f"questions-{form_idx}-reference_answer": q_data[
                        "reference_answer"
                    ],
                }
            )

        return data

    # ------------------------------------------
    # Gerenciamento próprio
    # ------------------------------------------

    def test_management_allows_creating_draft_without_questions(self):
        self.client.force_login(self.staff_user)

        response = self.client.post(
            reverse("interviews:manage_interview_create"),
            self._management_payload(is_published=False),
        )

        self.assertEqual(response.status_code, 302)
        interview = Interview.objects.get(title="Nova Entrevista")
        self.assertFalse(interview.is_published)

    def test_management_allows_saving_draft_with_question_without_criteria(self):
        self.client.force_login(self.staff_user)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=False)

        response = self.client.post(
            reverse(
                "interviews:manage_interview_update",
                args=[interview.pk],
            ),
            self._management_payload(interview, is_published=False),
        )

        self.assertEqual(response.status_code, 302)
        interview.refresh_from_db()
        self.assertFalse(interview.is_published)

    def test_management_rejects_publishing_without_questions(self):
        self.client.force_login(self.staff_user)

        create_response = self.client.post(
            reverse("interviews:manage_interview_create"),
            self._management_payload(is_published=True),
        )
        self.assertEqual(create_response.status_code, 200)
        self.assertFalse(
            Interview.objects.filter(title="Nova Entrevista").exists()
        )
        self.assertIn("is_published", create_response.context["form"].errors)

        interview = self._create_interview(is_published=False)
        update_response = self.client.post(
            reverse(
                "interviews:manage_interview_update",
                args=[interview.pk],
            ),
            self._management_payload(interview, is_published=True),
        )
        self.assertEqual(update_response.status_code, 200)
        self.assertIn("is_published", update_response.context["form"].errors)
        interview.refresh_from_db()
        self.assertFalse(interview.is_published)

    def test_management_rejects_publishing_with_question_without_criteria(self):
        self.client.force_login(self.staff_user)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=True)
        self._create_question(interview, position=2, with_criterion=False)

        response = self.client.post(
            reverse(
                "interviews:manage_interview_update",
                args=[interview.pk],
            ),
            self._management_payload(interview, is_published=True),
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn("is_published", response.context["form"].errors)
        interview.refresh_from_db()
        self.assertFalse(interview.is_published)

    def test_management_allows_publishing_when_all_questions_have_criteria(self):
        self.client.force_login(self.staff_user)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=True)
        self._create_question(interview, position=2, with_criterion=True)

        response = self.client.post(
            reverse(
                "interviews:manage_interview_update",
                args=[interview.pk],
            ),
            self._management_payload(interview, is_published=True),
        )

        self.assertEqual(response.status_code, 302)
        interview.refresh_from_db()
        self.assertTrue(interview.is_published)

    # ------------------------------------------
    # Django Admin + QuestionInline
    # ------------------------------------------

    def test_admin_allows_creating_draft_with_new_inline_question(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse("admin:interviews_interview_add"),
            self._admin_payload(
                is_published=False,
                extra_questions=[
                    {
                        "position": 1,
                        "topic": "APIs",
                        "statement": "O que é idempotência?",
                        "reference_answer": "Propriedade de repetir sem alterar resultado.",
                    }
                ],
            ),
        )

        self.assertEqual(response.status_code, 302)
        interview = Interview.objects.get(title="Nova Entrevista")
        self.assertFalse(interview.is_published)
        self.assertEqual(interview.questions.count(), 1)

    def test_admin_rejects_publishing_without_questions(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse("admin:interviews_interview_add"),
            self._admin_payload(is_published=True),
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(
            Interview.objects.filter(title="Nova Entrevista").exists()
        )
        self.assertContains(response, "sem perguntas cadastradas")

    def test_admin_rejects_publishing_with_new_inline_question(self):
        self.client.force_login(self.superuser)

        add_response = self.client.post(
            reverse("admin:interviews_interview_add"),
            self._admin_payload(
                is_published=True,
                extra_questions=[
                    {
                        "position": 1,
                        "topic": "HTTP",
                        "statement": "Diferença entre PUT e PATCH?",
                        "reference_answer": "Substituição total vs parcial.",
                    }
                ],
            ),
        )

        self.assertEqual(add_response.status_code, 200)
        self.assertFalse(
            Interview.objects.filter(title="Nova Entrevista").exists()
        )
        self.assertContains(add_response, "sem critérios de avaliação")

        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=True)

        change_response = self.client.post(
            reverse("admin:interviews_interview_change", args=[interview.pk]),
            self._admin_payload(
                interview,
                is_published=True,
                extra_questions=[
                    {
                        "position": 2,
                        "topic": "Banco",
                        "statement": "O que é índice?",
                        "reference_answer": "Estrutura de aceleração de busca.",
                    }
                ],
            ),
        )

        self.assertEqual(change_response.status_code, 200)
        self.assertContains(change_response, "sem critérios de avaliação")
        interview.refresh_from_db()
        self.assertFalse(interview.is_published)
        self.assertEqual(interview.questions.count(), 1)

    def test_admin_rejects_publishing_with_persisted_question_without_criteria(self):
        self.client.force_login(self.superuser)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=False)

        response = self.client.post(
            reverse("admin:interviews_interview_change", args=[interview.pk]),
            self._admin_payload(interview, is_published=True),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "sem critérios de avaliação")
        interview.refresh_from_db()
        self.assertFalse(interview.is_published)

    def test_admin_allows_publishing_when_deleting_incomplete_inline_question(self):
        self.client.force_login(self.superuser)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=True)
        incomplete = self._create_question(
            interview, position=2, with_criterion=False
        )

        response = self.client.post(
            reverse("admin:interviews_interview_change", args=[interview.pk]),
            self._admin_payload(
                interview,
                is_published=True,
                delete_question_ids=[incomplete.pk],
            ),
        )

        self.assertEqual(response.status_code, 302)
        interview.refresh_from_db()
        self.assertTrue(interview.is_published)
        self.assertEqual(interview.questions.count(), 1)

    def test_admin_allows_publishing_when_all_questions_have_criteria(self):
        self.client.force_login(self.superuser)
        interview = self._create_interview(is_published=False)
        self._create_question(interview, position=1, with_criterion=True)

        response = self.client.post(
            reverse("admin:interviews_interview_change", args=[interview.pk]),
            self._admin_payload(interview, is_published=True),
        )

        self.assertEqual(response.status_code, 302)
        interview.refresh_from_db()
        self.assertTrue(interview.is_published)