#!/usr/bin/env bash
# Send one request file to a running fdem API.
# Usage: ./examples/api_request.sh [examples/invoice.json]
set -euo pipefail

curl --fail-with-body --silent --show-error -H 'Content-Type: application/json' \
  --data-binary @"${1:-$(dirname "$0")/invoice.json}" "${API_URL:-http://127.0.0.1:8000}/v1/extract"
