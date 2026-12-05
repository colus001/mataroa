from timeit import default_timer as timer
from unicodedata import normalize

from django.conf import settings
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import redirect
from django.utils.http import MAX_URL_LENGTH

from main import denylist, models, scheme


def _redirect_to_domain(domain, path):
    normalized_path = normalize("NFKC", path)
    for separator in ("/", "\\"):
        if normalized_path.count(separator) != path.count(separator):
            return HttpResponseBadRequest()

    redirect_url = domain + path
    if "://" not in redirect_url:
        redirect_url = scheme.get_protocol() + "//" + redirect_url

    if len(redirect_url) > MAX_URL_LENGTH:
        return HttpResponseBadRequest()

    try:
        return redirect(redirect_url)
    except ValueError:
        return HttpResponseBadRequest()


def _retired_blog_path(path):
    if path in ("/", "/blog"):
        return ""
    if path.startswith("/blog/"):
        return path[5:]
    return path


def host_middleware(get_response):
    def middleware(request):
        host = request.META.get("HTTP_HOST")

        # no http Host header in testing
        if not host:
            return get_response(request)

        # allow localhost for webhooks and Caddy on-demand TLS validation
        if (host.startswith("localhost:") or host.startswith("127.0.0.1:")) and (
            request.path.startswith("/webhook/")
            or request.path.startswith("/accounts/domain/")
        ):
            return get_response(request)

        # Account URLs must never follow user-controlled blog redirects, which
        # could otherwise send password-reset tokens to an external domain.
        if host != settings.CANONICAL_HOST and request.path.startswith("/accounts/"):
            return redirect(
                scheme.get_protocol()
                + "//"
                + settings.CANONICAL_HOST
                + request.get_full_path()
            )

        if host == settings.CANONICAL_HOST:
            # this case is for mataroa.blog landing and dashboard pages
            # * don't set request.subdomain
            # * set theme if logged in
            # * return immediately
            if request.user.is_authenticated:
                request.theme_zialucia = request.user.theme_zialucia
                request.theme_sansserif = request.user.theme_sansserif
            return get_response(request)

        subdomain, _, parent_host = host.partition(".")
        if subdomain and parent_host == settings.CANONICAL_HOST:
            request.subdomain = subdomain

            # check if subdomain is disallowed
            if request.subdomain in denylist.DISALLOWED_USERNAMES:
                return redirect(f"{scheme.get_protocol()}//{settings.CANONICAL_HOST}")
            # check if subdomain exists as blog
            elif models.User.objects.filter(username=request.subdomain).exists():
                request.blog_user = models.User.objects.get(username=request.subdomain)

                # set theme
                request.theme_zialucia = request.blog_user.theme_zialucia
                request.theme_sansserif = request.blog_user.theme_sansserif

                # redirect to custom and/or retired urls for cases:
                # * logged out / anon users
                # * logged in but on other user's subdomain
                if not request.user.is_authenticated or (
                    request.user.is_authenticated
                    and request.user.username != request.subdomain
                ):
                    # user has retired their mataroa blog, redirect to new domain
                    if (
                        request.blog_user.redirect_domain
                        and request.blog_user.has_redirect_features
                    ):
                        return _redirect_to_domain(
                            request.blog_user.redirect_domain,
                            _retired_blog_path(request.path_info),
                        )

                    if request.blog_user.custom_domain:  # user has set custom domain
                        return _redirect_to_domain(
                            request.blog_user.custom_domain,
                            request.path_info,
                        )
            else:
                raise Http404()
        elif models.User.objects.filter(custom_domain=host).exists():
            # custom domain case

            request.blog_user = models.User.objects.get(custom_domain=host)
            request.subdomain = request.blog_user.username
            request.theme_zialucia = request.blog_user.theme_zialucia
            request.theme_sansserif = request.blog_user.theme_sansserif

            # if user has retired their mataroa blog (and keeps the custom domain)
            # redirect to new domain
            if (
                request.blog_user.redirect_domain
                and request.blog_user.has_redirect_features
            ):
                return _redirect_to_domain(
                    request.blog_user.redirect_domain,
                    _retired_blog_path(request.path_info),
                )

        else:
            return HttpResponseBadRequest()

        return get_response(request)

    return middleware


class CanonicalAuthorMiddleware:
    """Give authenticated content views their own blog on the management host."""

    author_views = {
        "blog_index",
        "post_create",
        "post_detail",
        "post_detail_p",
        "post_update",
        "post_delete",
        "page_create",
        "page_detail",
        "page_update",
        "page_delete",
        "comment_create_author",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_view(self, request, view_func, view_args, view_kwargs):
        if (
            settings.MANAGE_BLOG_ON_CANONICAL_HOST
            and request.META.get("HTTP_HOST") == settings.CANONICAL_HOST
            and request.user.is_authenticated
            and request.resolver_match.url_name in self.author_views
        ):
            request.canonical_blog_management = True
            request.blog_user = request.user
            request.subdomain = request.user.username


def speed_middleware(get_response):
    def middleware(request):
        request.start = timer()

        response = get_response(request)

        end = timer()
        response["X-Request-Time"] = end - request.start
        return response

    return middleware
