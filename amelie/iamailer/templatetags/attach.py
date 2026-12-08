from hashlib import md5
from email.mime.image import MIMEImage
from pathlib import Path

from django import template
from django.contrib.staticfiles import finders
from django.template.base import TemplateSyntaxError
from django.templatetags.static import StaticNode

register = template.Library()


@register.simple_tag(takes_context=True)
def attach_photo_thumbnail(context, photo):
    from amelie.files.models import Attachment

    if not isinstance(photo, Attachment) or not photo.public:
        return ''
    thumbnail = photo.thumb_file_medium
    if not thumbnail:
        return ''
    if context.get('render_preview'):
        return thumbnail.url

    filename = Path(thumbnail.name).name
    try:
        with thumbnail.open('rb') as image:
            attachment = MIMEImage(image.read(), name=filename)
    except (OSError, TypeError):
        return ''

    cid = f'activity-photo-{photo.pk}'
    attachment.add_header('Content-ID', f'<{cid}>')
    attachment.add_header('Content-Disposition', 'inline', filename=filename)
    context['inline_images'][cid] = attachment
    return f'cid:{cid}'


@register.tag
def attach_static(parser, token):
    bits = token.split_contents()
    if len(bits) != 2:
        raise TemplateSyntaxError("'{}' takes exactly one argument (static filename)".format(bits[0]))

    staticfilename = parser.compile_filter(bits[1])
    return AttachStaticNode(staticfilename)


class AttachStaticNode(template.Node):
    def __init__(self, staticfilename):
        self.staticfilename = staticfilename

    def render(self, context):
        staticfilename = self.staticfilename.resolve(context)

        # Check if the static file exists
        if not finders.find(staticfilename):
            raise TemplateSyntaxError("Static file {} could not be found.".format(staticfilename))

        cid = md5(staticfilename.encode()).hexdigest()
        context["attach_static"][cid] = staticfilename

        if context.get("render_preview", False):
            node = StaticNode(path=self.staticfilename)
            return node.render(context)

        return "cid:{}".format(cid)
