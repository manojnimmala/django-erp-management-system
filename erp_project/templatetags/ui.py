from django import template
from django.templatetags.static import static
from django.utils.html import format_html

register = template.Library()


@register.filter
def rupees(amount):
    """Write an amount the Indian way: 110000 becomes ₹1,10,000."""
    digits = str(abs(int(amount)))
    groups = [digits[-3:]]
    digits = digits[:-3]
    while digits:
        groups.insert(0, digits[-2:])
        digits = digits[:-2]
    sign = '-' if int(amount) < 0 else ''
    return f"{sign}₹{','.join(groups)}"


@register.simple_tag
def icon(name):
    """Draw one icon from static/icons.svg."""
    return format_html(
        '<svg class="icon" aria-hidden="true"><use href="{}#{}"/></svg>',
        static('icons.svg'), name,
    )


@register.simple_tag
def picture(name):
    """Draw a product picture from static/img/products/."""
    return format_html('<img class="picture" src="{}" alt="" width="96" height="96">',
                       static(f'img/products/{name}.webp'))


@register.filter
def initials(name):
    """Ravi Kumar becomes RK."""
    words = name.replace('_', ' ').split()
    return ''.join(word[0] for word in words[:2]).upper()
