from django.urls import path

from .views import ProjectDetailView, ProjectGoalView, ProjectListCreateView, ProjectMilestoneView

urlpatterns = [
    path("", ProjectListCreateView.as_view(), name="project-list-create"),
    path("<int:project_id>/", ProjectDetailView.as_view(), name="project-detail"),
    path("<int:project_id>/goals/", ProjectGoalView.as_view(), name="project-goals"),
    path("<int:project_id>/goals/<int:item_id>/", ProjectGoalView.as_view(), name="project-goal"),
    path("<int:project_id>/milestones/", ProjectMilestoneView.as_view(), name="project-milestones"),
    path(
        "<int:project_id>/milestones/<int:item_id>/",
        ProjectMilestoneView.as_view(),
        name="project-milestone",
    ),
]
