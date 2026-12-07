from django.utils.deprecation import MiddlewareMixin


class IframeCookieMiddleware(MiddlewareMixin):
    """
    Ensures session and CSRF cookies work seamlessly both inside HTTPS iframe
    previews (SameSite=None; Secure) and on local HTTP development (SameSite=Lax).
    """

    def process_response(self, request, response):
        if request.is_secure():
            for cookie_name in ("sessionid", "csrftoken"):
                if cookie_name in response.cookies:
                    response.cookies[cookie_name]["samesite"] = "None"
                    response.cookies[cookie_name]["secure"] = True
        return response
