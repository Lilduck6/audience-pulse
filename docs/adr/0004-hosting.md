# ADR 0004 — Run the portfolio demonstration locally

The portfolio uses the Docker Compose stack on the demonstrator’s computer.
A French-captioned recording shows a real session, including reopening a
channel link as an analyst from the other organisation.

The local overlay publishes only the web interface on loopback and keeps
PostgreSQL inside Docker. This choice keeps hosting costs at zero. A viewer
can watch the recording or run the application from the checkout. Public
HTTPS, remote deployment and cloud availability are outside this demonstration.
