from django.urls import path

from . import views

app_name = "practice"

urlpatterns = [
    # Início da entrevista
    path(
        "entrevistas/<slug:slug>/iniciar/",
        views.start_interview,
        name="start_interview",
    ),

    # Sessões
    path(
        "sessoes/<uuid:session_id>/",
        views.session_detail,
        name="session_detail",
    ),

    # Perguntas e respostas
    path(
        "sessoes/<uuid:session_id>/perguntas/<int:question_id>/",
        views.question_detail,
        name="question_detail",
    ),

    # Autoavaliação
    path(
        "sessoes/<uuid:session_id>/perguntas/<int:question_id>/avaliar/",
        views.assessment_detail,
        name="assessment_detail",
    ),

    # Conclusão
    path(
        "sessoes/<uuid:session_id>/concluir/",
        views.complete_session,
        name="complete_session",
    ),

    # Resultado
    path(
        "sessoes/<uuid:session_id>/resultado/",
        views.session_result,
        name="session_result",
    ),

    # Histórico
    path(
        "minhas-entrevistas/",
        views.session_history,
        name="session_history",
    ),
]