"""{% load console_i18n_tags %} after i18n: {% trans "Text" %} / {% trans "Text" as var %} use the Console Access
translations (Translation Admin), falling back to Django's catalog. Also {% console_js_i18n %} for console scripts."""
from django import template
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

from apps.base.utils.console_i18n_utils import ct, js_strings

register = template.Library()


class ConsoleTransNode(template.Node):
    def __init__(self, text, asvar):
        self.text, self.asvar = text, asvar

    def render(self, context):
        value = ct(self.text)
        if self.asvar:
            context[self.asvar] = value
            return ""
        return conditional_escape(value) if context.autoescape else value


@register.tag(name="trans")
def do_trans(parser, token):
    bits = token.split_contents()
    if len(bits) not in (2, 4) or (len(bits) == 4 and bits[2] != "as") or bits[1][0] not in "\"'" or bits[1][-1] != bits[1][0]:
        raise template.TemplateSyntaxError('Console trans supports {% trans "text" %} and {% trans "text" as var %} only.')
    return ConsoleTransNode(bits[1][1:-1], bits[3] if len(bits) == 4 else None)


@register.simple_tag
def console_js_i18n():
    """Defines window.hfT(text, vars) for console scripts; must render before them."""
    data = js_strings().replace("</", "<\\/")
    return mark_safe(
        "<script>window.HF_I18N=" + data + ";"
        "window.hfT=function(s,v){var t=(window.HF_I18N||{})[s]||s;"
        "if(v){Object.keys(v).forEach(function(k){t=t.split('{'+k+'}').join(v[k]);});}return t;};</script>"
    )


@register.filter(name="ct")
def ct_filter(value):
    """{{ field.label|ct }}: console translation for text held in a variable."""
    return ct(value)
