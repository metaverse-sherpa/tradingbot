from flask import Blueprint, make_response, request
from web_api.ssr_renderer import generate_ssr_html

ssr_bp = Blueprint('ssr', __name__)


@ssr_bp.route('/ssr/', defaults={'path': ''}, methods=['GET', 'HEAD'])
@ssr_bp.route('/ssr/<path:path>', methods=['GET', 'HEAD'])
def serve_ssr(path):
    html_content = generate_ssr_html("/" + path)
    response = make_response(html_content, 200)
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    response.headers['Cache-Control'] = 'public, max-age=300'
    # Only add noindex when hit directly via /ssr/* (not when Nginx internally proxies a public route)
    if request.headers.get('X-SSR-Proxy') != '1':
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response
