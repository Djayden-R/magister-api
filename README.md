# Magister Exporter

Magister Exporter is an async library that makes it possible to retrieve Magister student information using the username and password of the student.

> [!CAUTION]
> This project is not endorsed by or affiliated with Magister. This project uses webscraping and using it could result in negative consequences, I am not sure what, but I am not responsible for any damages resulting from use of this program.

## How to use it

### Authentication

In order to make requests to Magister account you need two things: the `user_id` and `bearer_token`. This can be done using the `fetch_magister_token()` function in the following way:

```python
from magister_export.auth import fetch_magister_token
import asyncio

user_token, user_id = asyncio.run(fetch_magister_token(base_url, username, password, headless=True))
```

Here is `base_url` the URL in a format of `[school].magister.net`, `username` the number you enter on your login screen, and `password` your account's Microsoft password.

> [!NOTE]
> A Magister bearer token is only valid for about an hour when I tested it, this may vary, so you should always try to catch ExpiredCredentials exceptions and then regenerate the credentials.

### Getting information

There are quite a few different things you can fetch using this library, below you can find all code examples of how to fetch them.

#### Lessons

Fetch all lessons from students calendar.

```python

```
