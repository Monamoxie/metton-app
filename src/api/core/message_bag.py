from django.utils.translation import gettext_lazy as _


class MessageBag:
    # validation based messages
    DATA_IS_INVALID = _("The {data} is invalid")
    DATA_NOT_ACTIVATED = _(
        "{data} has not been activated or one of it's properties has not been provided"
    )
    DATA_IS_EXPIRED = _("The {data} is expired")
    DATA_NOT_FOUND = _("{data} not found")
    DATA_VALIDATION_FAILURE = _("Unable to validate {data}")
    UNABLE_TO_GENERATE_DATA = _("Unable to generate {data}")

    DATA_IS_VALID = _("The {data} is valid")
    DATA_RETURNED_SUCCESSFULLY = _("Data returned successfully")
    DATA_ALREADY_VERIFIED = _("{data} is already verified")

    FIELD_IS_REQUIRED = _("The {field} is required")
    FIELD_IS_DUPLICATE = _("A {field} with this value already exists")
    FIELDS_DO_NOT_MATCH = _("{field} do not match")

    SUCCESSFUL_DATA_VALIDATION = _(
        "{data} has been successfully validated"
    )  # todo ::: DATA_VALIDATION_SUCCESS

    INVALID_REQUEST = _("Invalid request")  # todo ::: REQUEST_INVALID

    # action based messages
    CREATED_SUCCESSFULLY = _("{data} created successfully")
    UPDATED_SUCCESSFULLY = _("{data} updated successfully")
    DELETED_SUCCESSFULLY = _("{data} deleted successfully")
    SENT_SUCCESSFULLY = _("{data} has been sent successfully")
    SENT_SUCCESSFULLY_IF = _(
        SENT_SUCCESSFULLY + ", if the {channel} is valid and available"
    )

    # Generic messages
    GENERIC_ERROR_MESSAGE = _("An error occurred while processing your request")
    CALENDAR_DEFAULT_CANNOT_BE_DELETED = _(
        "The default calendar can't be deleted. Make another calendar the default first."
    )
    CALENDAR_LIMIT_REACHED = _("You can have up to {limit} personal calendars. Delete one to add another.")
    GOOGLE_CALENDAR_NOT_CONFIGURED = _("Google Calendar is not set up on this server")
    GOOGLE_CALENDAR_CONNECT_FAILED = _("Google would not connect the calendar. Please try again.")
    GOOGLE_CALENDAR_CONNECTED = _("Google Calendar connected")
    GOOGLE_CALENDAR_DISCONNECTED = _("Google Calendar disconnected")
    CALENDAR_IN_USE = _("This calendar still has bookings. Move or cancel them before deleting it.")
    CALENDAR_OWNER_ALREADY_HAS_ACCESS = _("The owner of a calendar already has full access to it.")
    CALENDAR_NOT_PERSONAL = _("Only personal calendars have their own booking hours and link.")
    CALENDAR_NOT_TEAM = _("Only team calendars have an access list or can be restricted.")
    CALENDAR_BLOCK_NOT_TEAM = _("Only team calendars can block time for everyone.")
    CALENDAR_BLOCK_END_BEFORE_START = _("The end must be after the start.")
    CALENDAR_BLOCK_TOO_LONG = _("A block can last at most {days} days.")
    GENERIC_SUCCESS_MESSAGE = _("Action completed successfully")
    ACTION_NOT_ALLOWED = _("You do not have permission to perform this action")

    # Authentication based messages
    INVALID_SIGNIN_CREDENTIALS = _("Invalid email or password")
    INVALID_PASSWORD = _("Invalid password")

    # Workspace
    WORKSPACE_LIMIT_REACHED = "You are only limited to 1 workspace"

    # Team
    TEAM_LIMIT_REACHED = "You are only limited to 20 teams per workspace"

    # Workspace Invitation
    ALREADY_A_WORKSPACE_MEMBER = _("{data} is already a member of this workspace")
    INVITATION_ALREADY_ACCEPTED = _("This invitation has already been accepted")
    INVITATION_EMAIL_MISMATCH = _(
        "This invitation was sent to a different email address"
    )

    # Waitlist
    WAITLIST_JOINED = _("You are on the waitlist")
    WAITLIST_NOT_NEEDED = _("That day is not fully booked")
    WAITLIST_FULL = _("The waitlist for that day is full")

    # Reviews
    REVIEW_RECEIVED = _("Thank you for your review")
    REVIEW_NOT_ALLOWED = _("This booking can't be reviewed")

    # Guests
    NO_SHOW_NOT_ALLOWED = _("Only a past, confirmed, one-off booking can be a no-show")
    ATTACHMENT_NOT_ALLOWED = _("Use a PDF, image, text or Office file up to 10 MB")
    ATTACHMENT_LIMIT_REACHED = _("You can keep at most {limit} files per guest")

    # Widget
    WIDGET_KEY_NOT_FOUND = _("This widget key does not exist or has been turned off")
    WIDGET_ORIGIN_NOT_ALLOWED = _("This website is not approved to use this widget key")
    WIDGET_KEY_LIMIT_REACHED = _("You can have at most {limit} active widget keys. Turn one off first.")
    WIDGET_CALENDAR_NOT_YOURS = _("That calendar is not one of your own calendars")
    WIDGET_RANGE_TOO_LONG = _("Ask for at most {days} days of times at once")
