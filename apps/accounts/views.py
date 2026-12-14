import logging

from django.contrib.auth.views import LoginView as DjangoLoginView

from .forms import LoginForm
from .throttle import LoginThrottle, client_ip

logger = logging.getLogger(__name__)


class LoginView(DjangoLoginView):
    """Kirish: `next` qo'llab-quvvatlanadi (xavfsiz tekshiruv bilan), urinishlar cheklangan."""

    template_name = "auth/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def _throttle(self, username: str) -> LoginThrottle:
        return LoginThrottle(username, client_ip(self.request))

    def post(self, request, *args, **kwargs):
        username = request.POST.get("username", "")
        throttle = self._throttle(username)
        if throttle.is_locked():
            logger.warning("Kirish bloklandi: user=%s ip=%s", username, client_ip(request))
            form = self.authentication_form(request=request)  # bog'lanmagan forma
            # Bog'lanmagan formada `cleaned_data` bo'lmaydi, `add_error` esa unga tayanadi.
            form.cleaned_data = {}
            form.add_error(
                None,
                f"Juda ko'p muvaffaqiyatsiz urinish. {throttle.minutes_left()} daqiqadan "
                "keyin qayta urinib ko'ring.",
            )
            return self.render_to_response(self.get_context_data(form=form), status=429)
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        self._throttle(self.request.POST.get("username", "")).reset()
        return super().form_valid(form)

    def form_invalid(self, form):
        username = form.data.get("username", "")
        self._throttle(username).register_failure()
        logger.warning("Kirish muvaffaqiyatsiz: user=%s ip=%s", username, client_ip(self.request))
        return super().form_invalid(form)
