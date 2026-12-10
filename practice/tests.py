from importlib import import_module
from unittest.mock import Mock, call

from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import AutoField
from django.test import SimpleTestCase, TestCase

from interviews.models import (
    Interview,
    Question,
    EvaluationCriterion,
)
from .models import (
    InterviewSession,
    Answer,
    CriterionAssessment,
)
from .services import (
    start_interview_session,
    save_answer,
    save_criterion_assessments,
    get_session_completion_errors,
    complete_interview_session,
)


User = get_user_model()


class PracticeSequenceResetMigrationTests(SimpleTestCase):

    def test_reset_sequences_uses_only_auto_increment_models(self):
        reset_sequences = import_module(
            "practice.migrations.0003_reset_sequences"
        ).reset_sequences
        expected_models = [
            Answer,
            CriterionAssessment,
        ]
        model_lookup = {
            ("practice", "Answer"): Answer,
            ("practice", "CriterionAssessment"): CriterionAssessment,
        }
        historical_apps = Mock()
        historical_apps.get_model.side_effect = (
            lambda app_label, model_name: model_lookup[
                (app_label, model_name)
            ]
        )

        schema_editor = Mock()
        statements = [
            "RESET SEQUENCE answer",
            "RESET SEQUENCE criterion_assessment",
        ]
        schema_editor.connection.ops.sequence_reset_sql.return_value = (
            statements
        )

        reset_sequences(historical_apps, schema_editor)

        historical_apps.get_model.assert_has_calls([
            call("practice", "Answer"),
            call("practice", "CriterionAssessment"),
        ])
        self.assertEqual(historical_apps.get_model.call_count, 2)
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
        self.assertNotIsInstance(InterviewSession._meta.pk, AutoField)
        self.assertEqual(
            schema_editor.execute.call_args_list,
            [call(statement) for statement in statements],
        )


class InterviewServiceTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="usuario_teste",
            password="SenhaTeste123!",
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
            reference_answer=(
                "Uma API REST é uma interface baseada em princípios REST."
            ),
            topic="APIs",
            position=1,
        )

        self.criteria = [
            EvaluationCriterion.objects.create(
                question=self.question,
                description="Identifica o conceito de API.",
                position=1,
            ),
            EvaluationCriterion.objects.create(
                question=self.question,
                description="Explica os princípios REST.",
                position=2,
            ),
        ]

    def create_session(self):
        return start_interview_session(
            user=self.user,
            interview=self.interview,
        )

    def create_answer(self, session):
        return save_answer(
            session=session,
            question=self.question,
            response="Uma API REST permite comunicação entre sistemas.",
        )

    # ------------------------------------------
    # Criação de sessões
    # ------------------------------------------

    def test_start_published_interview(self):
        session = self.create_session()

        self.assertEqual(session.user, self.user)
        self.assertEqual(session.interview, self.interview)
        self.assertEqual(
            session.status,
            InterviewSession.Status.IN_PROGRESS,
        )

    def test_cannot_start_unpublished_interview(self):
        self.interview.is_published = False
        self.interview.save()

        with self.assertRaises(ValidationError):
            self.create_session()

        self.assertEqual(InterviewSession.objects.count(), 0)

    def test_cannot_start_interview_without_questions(self):
        self.question.delete()

        with self.assertRaises(ValidationError):
            self.create_session()

        self.assertEqual(InterviewSession.objects.count(), 0)

    def test_cannot_start_interview_with_question_without_criteria(self):
        Question.objects.create(
            interview=self.interview,
            statement="O que é HTTP?",
            reference_answer="Um protocolo de comunicação.",
            topic="HTTP",
            position=2,
        )

        with self.assertRaises(ValidationError):
            self.create_session()

        self.assertEqual(InterviewSession.objects.count(), 0)

    def test_start_published_interview_with_all_questions_configured(self):
        second_question = Question.objects.create(
            interview=self.interview,
            statement="O que é HTTP?",
            reference_answer="Um protocolo de comunicação.",
            topic="HTTP",
            position=2,
        )
        EvaluationCriterion.objects.create(
            question=second_question,
            description="Define HTTP corretamente.",
            position=1,
        )

        session = self.create_session()

        self.assertEqual(InterviewSession.objects.count(), 1)
        self.assertEqual(session.interview, self.interview)
        self.assertEqual(
            session.status,
            InterviewSession.Status.IN_PROGRESS,
        )

    # ------------------------------------------
    # Salvamento de respostas
    # ------------------------------------------

    def test_save_answer_creates_and_updates_answer(self):
        session = self.create_session()
        answer = self.create_answer(session)
        original_id = answer.pk

        updated_answer = save_answer(
            session=session,
            question=self.question,
            response="Resposta revisada sobre APIs REST.",
        )

        self.assertEqual(updated_answer.pk, original_id)
        self.assertEqual(
            updated_answer.response,
            "Resposta revisada sobre APIs REST.",
        )
        self.assertEqual(
            Answer.objects.filter(
                session=session,
                question=self.question,
            ).count(),
            1,
        )

    def test_cannot_answer_question_from_another_interview(self):
        session = self.create_session()

        another_interview = Interview.objects.create(
            title="Banco de dados",
            slug="banco-dados",
            description="Outra entrevista.",
            area="Banco de dados",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        another_question = Question.objects.create(
            interview=another_interview,
            statement="O que é SQL?",
            reference_answer="Linguagem de consulta.",
            position=1,
        )

        with self.assertRaises(ValidationError):
            save_answer(
                session=session,
                question=another_question,
                response="Resposta inválida.",
            )

    def test_cannot_update_answer_after_completion(self):
        session = self.create_session()
        session.status = InterviewSession.Status.COMPLETED
        session.save()

        with self.assertRaises(ValidationError):
            self.create_answer(session)

    def test_cannot_update_answer_from_stale_session_after_completion(self):
        session = self.create_session()
        answer = self.create_answer(session)
        evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }
        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=evaluations,
        )

        stale_session = InterviewSession.objects.get(pk=session.pk)
        complete_interview_session(
            session=InterviewSession.objects.get(pk=session.pk),
        )
        answer.refresh_from_db()
        original_response = answer.response

        with self.assertRaises(ValidationError):
            save_answer(
                session=stale_session,
                question=self.question,
                response="Resposta após a conclusão.",
            )

        answer.refresh_from_db()
        self.assertEqual(answer.response, original_response)
        self.assertEqual(
            Answer.objects.filter(session=session).count(),
            1,
        )

    # ------------------------------------------
    # Autoavaliação
    # ------------------------------------------

    def test_save_criterion_assessments(self):
        session = self.create_session()
        answer = self.create_answer(session)

        evaluations = {
            self.criteria[0].pk: True,
            self.criteria[1].pk: False,
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=evaluations,
        )

        self.assertEqual(
            CriterionAssessment.objects.filter(
                answer=answer
            ).count(),
            2,
        )

        assessments = {
            item.criterion_id: item.met
            for item in answer.assessments.all()
        }

        self.assertEqual(assessments, evaluations)

    def test_can_update_existing_assessments(self):
        session = self.create_session()
        answer = self.create_answer(session)

        first_evaluation = {
            self.criteria[0].pk: True,
            self.criteria[1].pk: False,
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=first_evaluation,
        )

        second_evaluation = {
            self.criteria[0].pk: False,
            self.criteria[1].pk: True,
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=second_evaluation,
        )

        self.assertEqual(
            CriterionAssessment.objects.filter(
                answer=answer
            ).count(),
            2,
        )

        assessments = {
            item.criterion_id: item.met
            for item in answer.assessments.all()
        }

        self.assertEqual(assessments, second_evaluation)

    def test_cannot_update_assessments_from_stale_session_after_completion(self):
        session = self.create_session()
        answer = self.create_answer(session)
        original_evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }
        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=original_evaluations,
        )

        stale_session = InterviewSession.objects.get(pk=session.pk)
        complete_interview_session(
            session=InterviewSession.objects.get(pk=session.pk),
        )
        rejected_evaluations = {
            criterion.pk: False
            for criterion in self.criteria
        }

        with self.assertRaises(ValidationError):
            save_criterion_assessments(
                session=stale_session,
                answer=answer,
                evaluations=rejected_evaluations,
            )

        assessments = {
            item.criterion_id: item.met
            for item in answer.assessments.all()
        }
        self.assertEqual(assessments, original_evaluations)
        self.assertEqual(
            CriterionAssessment.objects.filter(answer=answer).count(),
            len(self.criteria),
        )

    def test_cannot_save_incomplete_assessments(self):
        session = self.create_session()
        answer = self.create_answer(session)

        incomplete_evaluation = {
            self.criteria[0].pk: True,
        }

        with self.assertRaises(ValidationError):
            save_criterion_assessments(
                session=session,
                answer=answer,
                evaluations=incomplete_evaluation,
            )

        self.assertEqual(answer.assessments.count(), 0)

    def test_cannot_assess_answer_from_another_session(self):
        first_session = self.create_session()
        second_session = self.create_session()

        answer = self.create_answer(first_session)

        evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }

        with self.assertRaises(ValidationError):
            save_criterion_assessments(
                session=second_session,
                answer=answer,
                evaluations=evaluations,
            )

    # ------------------------------------------
    # Verificação de conclusão
    # ------------------------------------------

    def test_completion_fails_when_question_is_unanswered(self):
        session = self.create_session()

        errors = get_session_completion_errors(session=session)

        self.assertTrue(errors)
        self.assertTrue(
            any(
                "ainda não foi respondida" in error
                for error in errors
            )
        )

    def test_completion_fails_when_criteria_are_pending(self):
        session = self.create_session()
        self.create_answer(session)

        errors = get_session_completion_errors(session=session)

        self.assertTrue(errors)
        self.assertTrue(
            any(
                "critérios pendentes" in error
                for error in errors
            )
        )

    def test_completion_fails_when_question_has_no_criteria(self):
        session = self.create_session()
        self.question.criteria.all().delete()
        self.create_answer(session)

        errors = get_session_completion_errors(session=session)

        self.assertTrue(errors)
        self.assertTrue(
            any(
                "não possui critérios" in error
                for error in errors
            )
        )

    # ------------------------------------------
    # Conclusão da entrevista
    # ------------------------------------------

    def test_complete_interview_session(self):
        session = self.create_session()
        answer = self.create_answer(session)

        evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=evaluations,
        )

        completed_session = complete_interview_session(
            session=session,
        )

        self.assertEqual(
            completed_session.status,
            InterviewSession.Status.COMPLETED,
        )
        self.assertIsNotNone(completed_session.completed_at)

    def test_cannot_complete_session_with_pending_items(self):
        session = self.create_session()

        with self.assertRaises(ValidationError):
            complete_interview_session(session=session)

        session.refresh_from_db()

        self.assertEqual(
            session.status,
            InterviewSession.Status.IN_PROGRESS,
        )
        self.assertIsNone(session.completed_at)

    def test_cannot_complete_session_twice(self):
        session = self.create_session()
        answer = self.create_answer(session)

        evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=evaluations,
        )

        complete_interview_session(session=session)

        with self.assertRaises(ValidationError):
            complete_interview_session(session=session)

    def test_cannot_complete_session_from_stale_instance(self):
        session = self.create_session()
        answer = self.create_answer(session)

        evaluations = {
            criterion.pk: True
            for criterion in self.criteria
        }

        save_criterion_assessments(
            session=session,
            answer=answer,
            evaluations=evaluations,
        )

        stale_session = InterviewSession.objects.get(pk=session.pk)
        complete_interview_session(session=session)
        completed_at = InterviewSession.objects.get(
            pk=session.pk,
        ).completed_at

        with self.assertRaises(ValidationError):
            complete_interview_session(session=stale_session)

        stale_session.refresh_from_db()

        self.assertEqual(
            stale_session.status,
            InterviewSession.Status.COMPLETED,
        )
        self.assertEqual(stale_session.completed_at, completed_at)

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

        self.question_one = Question.objects.create(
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

        self.criterion_one = EvaluationCriterion.objects.create(
            question=self.question_one,
            description="Identifica o conceito de API.",
            position=1,
        )

        self.criterion_two = EvaluationCriterion.objects.create(
            question=self.question_one,
            description="Explica os princípios REST.",
            position=2,
        )

        EvaluationCriterion.objects.create(
            question=self.question_two,
            description="Identifica HTTP como protocolo.",
            position=1,
        )

    def create_session(self, user=None):
        return InterviewSession.objects.create(
            user=user or self.user,
            interview=self.interview,
        )

    def create_completed_session(self):
        session = self.create_session()

        questions = [
            self.question_one,
            self.question_two,
        ]

        for question in questions:
            answer = Answer.objects.create(
                session=session,
                question=question,
                response="Resposta de teste.",
            )

            for criterion in question.criteria.all():
                CriterionAssessment.objects.create(
                    answer=answer,
                    criterion=criterion,
                    met=True,
                )

        return session

    # ------------------------------------------
    # Início de sessões
    # ------------------------------------------

    def test_anonymous_user_cannot_start_interview(self):
        response = self.client.post(
            reverse(
                "practice:start_interview",
                kwargs={"slug": self.interview.slug},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(InterviewSession.objects.count(), 0)

    def test_authenticated_user_can_start_interview(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "practice:start_interview",
                kwargs={"slug": self.interview.slug},
            )
        )

        self.assertEqual(response.status_code, 302)

        session = InterviewSession.objects.get()

        self.assertEqual(session.user, self.user)
        self.assertEqual(session.interview, self.interview)
        self.assertEqual(
            session.status,
            InterviewSession.Status.IN_PROGRESS,
        )

    def test_authenticated_user_cannot_start_interview_with_question_without_criteria(self):
        Question.objects.create(
            interview=self.interview,
            statement="O que é SQL?",
            reference_answer="Linguagem de consulta estruturada.",
            topic="Banco de dados",
            position=3,
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "practice:start_interview",
                kwargs={"slug": self.interview.slug},
            )
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            response.url,
            reverse(
                "interviews:interview_detail",
                kwargs={"slug": self.interview.slug},
            ),
        )
        self.assertEqual(InterviewSession.objects.count(), 0)

        messages = list(response.wsgi_request._messages)
        self.assertTrue(
            any(
                "sem critérios de avaliação" in str(message)
                for message in messages
            )
        )

    # ------------------------------------------
    # Segurança das sessões
    # ------------------------------------------

    def test_user_cannot_access_another_users_session(self):
        session = self.create_session(user=self.other_user)

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 404)

    # ------------------------------------------
    # Estados das perguntas na sessão
    # ------------------------------------------

    def test_session_detail_displays_pending_and_awaiting_assessment_states(self):
        session = self.create_session()

        Answer.objects.create(
            session=session,
            question=self.question_one,
            response="Resposta inicial sobre API REST.",
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aguardando autoavaliação")
        self.assertContains(response, "Pendente")
        self.assertContains(response, "Editar resposta")
        self.assertContains(response, "Autoavaliar")
        self.assertContains(response, "Responder")
        self.assertNotContains(response, "Avaliada")

    def test_session_detail_treats_partial_assessment_as_awaiting_assessment(self):
        session = self.create_session()

        answer = Answer.objects.create(
            session=session,
            question=self.question_one,
            response="Resposta sobre API REST.",
        )

        CriterionAssessment.objects.create(
            answer=answer,
            criterion=self.criterion_one,
            met=True,
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Aguardando autoavaliação")
        self.assertNotContains(response, "Avaliada")

    def test_session_detail_displays_assessed_state_when_all_criteria_evaluated(self):
        session = self.create_session()

        answer = Answer.objects.create(
            session=session,
            question=self.question_one,
            response="Resposta completa sobre API REST.",
        )

        CriterionAssessment.objects.create(
            answer=answer,
            criterion=self.criterion_one,
            met=True,
        )
        CriterionAssessment.objects.create(
            answer=answer,
            criterion=self.criterion_two,
            met=False,
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Avaliada")
        self.assertContains(response, "Autoavaliar")

    def test_session_detail_hides_assess_button_when_question_has_no_criteria(self):
        session = self.create_session()

        question_without_criteria = Question.objects.create(
            interview=self.interview,
            statement="Pergunta sem critérios?",
            reference_answer="Resposta.",
            topic="Geral",
            position=3,
        )

        Answer.objects.create(
            session=session,
            question=question_without_criteria,
            response="Resposta registrada anteriormente.",
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Sem critérios de avaliação")
        self.assertContains(response, "Editar resposta")
        self.assertNotContains(response, "Autoavaliar")
        self.assertNotContains(
            response,
            reverse(
                "practice:assessment_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": question_without_criteria.pk,
                },
            ),
        )

    # ------------------------------------------
    # Respostas
    # ------------------------------------------

    def test_answer_post_creates_answer(self):
        session = self.create_session()

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "practice:question_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": self.question_one.pk,
                },
            ),
            {
                "response": "Uma API REST segue os princípios REST.",
            },
        )

        self.assertEqual(response.status_code, 302)

        answer = Answer.objects.get(
            session=session,
            question=self.question_one,
        )

        self.assertEqual(
            answer.response,
            "Uma API REST segue os princípios REST.",
        )

    # ------------------------------------------
    # Autoavaliação
    # ------------------------------------------

    def test_assessment_post_records_checked_and_unchecked_criteria(self):
        session = self.create_session()

        answer = Answer.objects.create(
            session=session,
            question=self.question_one,
            response="Resposta sobre API REST.",
        )

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "practice:assessment_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": self.question_one.pk,
                },
            ),
            {
                f"criterion_{self.criterion_one.pk}": "on",
            },
        )

        self.assertEqual(response.status_code, 302)
        self.assertEqual(answer.assessments.count(), 2)

        assessments = {
            item.criterion_id: item.met
            for item in answer.assessments.all()
        }

        self.assertTrue(assessments[self.criterion_one.pk])
        self.assertFalse(assessments[self.criterion_two.pk])

    def test_assessment_detail_without_answer_shows_error_and_redirects(self):
        session = self.create_session()

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:assessment_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": self.question_one.pk,
                },
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse(
                "practice:question_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": self.question_one.pk,
                },
            ),
        )

        messages = list(response.wsgi_request._messages)

        self.assertTrue(
            any(
                "responder à pergunta" in str(message)
                for message in messages
            )
        )

    def test_assessment_detail_with_answer_works(self):
        session = self.create_session()

        Answer.objects.create(
            session=session,
            question=self.question_one,
            response="Resposta de teste.",
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:assessment_detail",
                kwargs={
                    "session_id": session.pk,
                    "question_id": self.question_one.pk,
                },
            )
        )

        self.assertEqual(response.status_code, 200)

    # ------------------------------------------
    # Conclusão
    # ------------------------------------------

    def test_incomplete_session_cannot_be_completed(self):
        session = self.create_session()

        self.client.force_login(self.user)

        response = self.client.post(
            reverse(
                "practice:complete_session",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 302)

        session.refresh_from_db()

        self.assertEqual(
            session.status,
            InterviewSession.Status.IN_PROGRESS,
        )
        self.assertIsNone(session.completed_at)

    def test_completed_session_displays_result(self):
        session = self.create_completed_session()

        self.client.force_login(self.user)

        complete_response = self.client.post(
            reverse(
                "practice:complete_session",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(complete_response.status_code, 302)

        session.refresh_from_db()

        self.assertEqual(
            session.status,
            InterviewSession.Status.COMPLETED,
        )

        result_response = self.client.get(
            reverse(
                "practice:session_result",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(result_response.status_code, 200)
        self.assertContains(result_response, "100%")

    def test_result_is_not_available_before_completion(self):
        session = self.create_session()

        self.client.force_login(self.user)

        response = self.client.get(
            reverse(
                "practice:session_result",
                kwargs={"session_id": session.pk},
            )
        )

        self.assertEqual(response.status_code, 302)

        self.assertEqual(
            response.url,
            reverse(
                "practice:session_detail",
                kwargs={"session_id": session.pk},
            ),
        )

    # ------------------------------------------
    # Histórico
    # ------------------------------------------

    def test_history_only_displays_current_users_sessions(self):
        self.create_session()

        private_interview = Interview.objects.create(
            title="Entrevista privada de outro usuário",
            slug="entrevista-privada",
            description="Outra entrevista.",
            area="Backend",
            difficulty=Interview.Difficulty.BEGINNER,
            estimated_minutes=15,
            is_published=True,
        )

        InterviewSession.objects.create(
            user=self.other_user,
            interview=private_interview,
        )

        self.client.force_login(self.user)

        response = self.client.get(
            reverse("practice:session_history")
        )

        self.assertEqual(response.status_code, 200)

        self.assertContains(
            response,
            "Fundamentos de Back-end",
        )

        self.assertNotContains(
            response,
            "Entrevista privada de outro usuário",
        )