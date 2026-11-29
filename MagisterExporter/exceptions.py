class UnknownError(Exception):
    """Raise when you have no idea what happend"""
    pass


class IncorrectUsername(Exception):
    """Raise when username is not correct"""
    pass


class IncorrectPassword(Exception):
    """Raise when code has retried the max amount of times"""
    pass


class FetchingError(Exception):
    """Raise when program is unable to fetch a header from a request"""
    pass


class ExpiredCredentials(Exception):
    """Raise when credentials don't work anymore when fetching data"""
    pass
