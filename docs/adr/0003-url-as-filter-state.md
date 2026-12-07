# 0003: The URL holds the filters

Date: 2026-12-07. Status: accepted.

## Context

A programming manager wants to send a colleague "this view": a period and a channel. Reloading
or using the back button must not lose it.

## Decision

- The period and the channel are query parameters (`?from=&to=&channel=`). The address bar is the
  only place they are stored; components read them from it.
- Anything invalid (impossible date, reversed period, unknown channel) falls back to the default
  view, without an error. The API validates the same things again.
- While the channel list is still loading, the channel of the URL is neither used nor erased.
- The URL carries no data and no identity. Opening a shared link requires signing in, and a
  channel of another organisation is ignored.

A client-side store was rejected: it would have to be kept in step with the URL anyway.

## Consequences

- A view is a link, and the back button works.
- After sign-in the app returns to the requested view. The `next` address is followed only when
  it is a page of this application.
- Signing out forgets the view, so that the next person does not inherit it.
