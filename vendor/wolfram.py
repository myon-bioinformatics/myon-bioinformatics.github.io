"""Wolfram|Alpha: how to call it, registered once for every consumer (a public page, SSIS, any Python caller).

Wolfram|Alpha is a proprietary service, so nothing of it is stored here: no engine, no data, no client library (the
official JavaScript one is CC BY-NC 4.0 and "not intended for use in the frontend"), and no AppID. What is registered
is three ways in, each within what Wolfram's own pages say (read on 2026-12-27):

- `handoff`: for a public page. The visitor's own input goes to the visitor's clipboard and the site opens in their
  browser, where they paste it. No key and no request from this side. It deliberately gives no address that carries the
  input: the site terms put deep links "created automatically in response to user input" under the limits on use.
- `link`: a deep link to one specific result, for a query the *author* of a page wrote ("We are happy for you to link
  to the Wolfram|Alpha website, including deep links to specific results"). Never feed it a visitor's input.
- `answer`: for a server or a local program that has its own AppID. One GET of the Short Answers API. The AppID is the
  caller's, is passed in by the caller (`source_access` reads the environment variable `WOLFRAM_APP_ID` at call time),
  and never appears in a record or an error. Not for a browser: AppIDs may not be distributed (and client
  authors report no CORS header). Free use is non-commercial, up to 2,000 calls a month. Records are not cached here.

A reader takes the arguments and, for `answer`, `get(url) -> text` and `appid`; arguments are checked before any request.
"""
from __future__ import annotations

import re
from typing import Any, Callable
from urllib.parse import quote_plus, urlencode

SITE = 'https://www.wolframalpha.com/'
API = 'https://api.wolframalpha.com/v1/result'
TERMS = 'https://www.wolframalpha.com/termsofuse'
API_DOCS = 'https://products.wolframalpha.com/short-answers-api/documentation'
CREDIT = 'Computed by Wolfram|Alpha'
MAX_QUERY = 200
_ARGUMENTS = {'handoff': {'query'}, 'link': {'query'}, 'answer': {'query', 'units'}}


def _query(args: dict) -> str:
    query = args.get('query')
    text = re.sub(r'\s+', ' ', query).strip() if isinstance(query, str) else ''
    if not text or len(text) > MAX_QUERY or not text.isprintable():
        raise ValueError(f'query is printable text of 1 to {MAX_QUERY} characters')
    return text


def handoff(args: dict) -> dict:
    """What a public page needs to pass a visitor's input on: the text to copy and the address to open (without the text)."""
    return {'schema': 'wolfram-handoff/1', 'copy': _query(args), 'open_url': SITE, 'terms_url': TERMS, 'needs_key': False}


def link(args: dict) -> dict:
    """A deep link to the result of a query the author wrote."""
    query = _query(args)
    return {'schema': 'wolfram-link/1', 'query': query, 'url': f'{SITE}input?i={quote_plus(query)}', 'terms_url': TERMS, 'needs_key': False}


def answer(args: dict, get: Callable[[str], str], appid: str) -> dict:
    """The one-line answer of the Short Answers API, with the credit its terms ask for."""
    query, units = _query(args), args.get('units', 'metric')
    if units not in ('metric', 'imperial'):
        raise ValueError('units is metric or imperial')
    if not isinstance(appid, str) or not re.fullmatch(r'[A-Za-z0-9-]{6,64}', appid):
        raise ValueError('answer needs your own Wolfram AppID in the environment variable WOLFRAM_APP_ID')
    try:
        text = get(f'{API}?{urlencode({"appid": appid, "i": query, "units": units})}').strip()
    except Exception as exc:                          # the address holds the AppID: pass on the status, never the request
        code = getattr(exc, 'code', None)
        if code == 501:
            raise LookupError('Wolfram|Alpha has no short answer for this query') from None
        raise RuntimeError(f'Wolfram|Alpha did not answer ({f"HTTP {code}" if code else type(exc).__name__})') from None
    if not text or appid in text:
        raise RuntimeError('unexpected answer from Wolfram|Alpha')
    return {'schema': 'wolfram-answer/1', 'query': query, 'units': units, 'answer': text, 'credit': CREDIT, 'credit_url': SITE,
            'terms_url': TERMS, 'docs_url': API_DOCS}


READERS: dict[str, Callable[..., Any]] = {'handoff': handoff, 'link': link, 'answer': answer}


def read(name: str, args: dict, *transport: Any) -> dict:
    """Run reader `name`; `answer` also takes (get, appid). Argument names outside the reader's own are errors."""
    if not isinstance(args, dict) or set(args) - _ARGUMENTS[name]:
        raise ValueError('unknown argument name for ' + name)
    return READERS[name](args, *transport)
