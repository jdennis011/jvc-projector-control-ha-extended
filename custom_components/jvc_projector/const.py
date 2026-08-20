"""Constants for the jvc_projector integration."""

NAME = "JVC Projector"
DOMAIN = "jvc_projector"
MANUFACTURER = "JVC"

# NZ series lens memory (installation mode) loads move focus/zoom/shift and can
# take up to a minute. The projector delays the operation ack until the move
# completes, so the ack wait needs to cover the full move time.
LENS_OPERATION_TIMEOUT = 90.0

# Total time to wait for the projector to report the requested state after an
# operation, and the delay between confirmation polls.
CONFIRM_TIMEOUT = 120.0
CONFIRM_INTERVAL = 2.0
