from flask import Blueprint, make_response, request
from web_api.ssr_renderer import generate_ssr_html

ssr_bp = Blueprint('ssr', __name__)


@ssr_bp.route('/ssr/', defaults={'path': ''}, methods=['GET', 'HEAD'])
@ssr_bp.route('/ssr/<path:path>', methods=['GET', 'HEAD'])
def serve_ssr(path):
    html_content, status_code = generate_ssr_html("/" + path)
    response = make_response(html_content, status_code)
    response.headers['Content-Type'] = 'text/html; charset=utf-8'
    response.headers['Cache-Control'] = 'public, max-age=300' if status_code == 200 else 'no-store'
    # Add noindex on direct /ssr/* hits OR on 404 unknown routes (prevents soft-404 canonical conflicts)
    if status_code == 404 or request.headers.get('X-SSR-Proxy') != '1':
        response.headers['X-Robots-Tag'] = 'noindex, nofollow'
    return response
