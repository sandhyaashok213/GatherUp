class GatherUpError(Exception):
    status_code = 400
    code = "application_error"

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)

class EventNotFound(GatherUpError):
    status_code = 404
    code = "event_not_found"

class EventFull(GatherUpError):
    status_code = 400
    code = "event_full"

class DuplicateRSVP(GatherUpError):
    status_code = 400
    code = "duplicate_rsvp"

class CancelledEvent(GatherUpError):
    status_code = 400
    code = "event_cancelled"

class UnauthorizedCancellation(GatherUpError):
    status_code = 403
    code = "unauthorized_cancellation"

class UserNotFound(GatherUpError):
    status_code = 404
    code = "user_not_found"
