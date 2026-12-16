from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),

    # student
    path("student/", views.student_dashboard, name="student_dashboard"),
    path("student/courses/", views.course_list, name="course_list"),
    path("student/generate/", views.generate, name="generate"),
    path("student/choose/", views.choose_option, name="choose_option"),
    path("student/plan/", views.my_plan, name="my_plan"),
    path("student/plan/submit/", views.submit_plan, name="submit_plan"),

    # advisor
    path("advisor/", views.advisor_dashboard, name="advisor_dashboard"),
    path("advisor/plan/<int:pk>/", views.review_plan, name="review_plan"),
]
