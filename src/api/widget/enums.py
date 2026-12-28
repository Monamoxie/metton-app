from django.db import models


class WidgetMode(models.TextChoices):
    INLINE = "inline", "Inline"
    POPUP = "popup", "Popup"


class WidgetTheme(models.TextChoices):
    AUTO = "auto", "Match the visitor's device"
    LIGHT = "light", "Light"
    DARK = "dark", "Dark"


class WidgetFont(models.TextChoices):
    INHERIT = "inherit", "Same as the website"
    SYSTEM = "system", "System sans-serif"
    SERIF = "serif", "Serif"
