from django.urls import path

from . import views

app_name = "interviews"

urlpatterns = [
    # Catálogo
    path(
        "",
        views.interview_list,
        name="interview_list",
    ),

    path(
        "entrevistas/<slug:slug>/",
        views.interview_detail,
        name="interview_detail",
    ),

    # Gerenciamento de entrevistas
    path(
        "gerenciar/entrevistas/",
        views.manage_interview_list,
        name="manage_interview_list",
    ),

    path(
        "gerenciar/entrevistas/nova/",
        views.manage_interview_create,
        name="manage_interview_create",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/editar/",
        views.manage_interview_update,
        name="manage_interview_update",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/excluir/",
        views.manage_interview_delete,
        name="manage_interview_delete",
    ),

    # Perguntas
    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/",
        views.manage_question_list,
        name="manage_question_list",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/nova/",
        views.manage_question_create,
        name="manage_question_create",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/editar/",
        views.manage_question_update,
        name="manage_question_update",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/excluir/",
        views.manage_question_delete,
        name="manage_question_delete",
    ),

    # Critérios de avaliação
    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/criterios/",
        views.manage_criterion_list,
        name="manage_criterion_list",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/criterios/novo/",
        views.manage_criterion_create,
        name="manage_criterion_create",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/criterios/<int:criterion_id>/editar/",
        views.manage_criterion_update,
        name="manage_criterion_update",
    ),

    path(
        "gerenciar/entrevistas/<int:interview_id>/perguntas/<int:question_id>/criterios/<int:criterion_id>/excluir/",
        views.manage_criterion_delete,
        name="manage_criterion_delete",
    ),
]