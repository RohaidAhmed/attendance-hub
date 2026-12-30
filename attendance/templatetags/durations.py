from django import template

register = template.Library()


@register.filter
def hms(hours):
    minutes, seconds = divmod(round(hours * 3600), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"
