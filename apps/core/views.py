from django.views.generic import TemplateView


class HomeView(TemplateView):
    template_name = "core/home.html"


class LeadershipView(TemplateView):
    template_name = "core/leadership.html"
