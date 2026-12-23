#!/bin/bash
# Put a file or a folder in the game's Cloudflare bucket: upload.sh <file or folder> <name in the bucket>
#   upload.sh unreal/Release/dist/TayeletRacer-1.0.0.dmg TayeletRacer-1.0.0.dmg
# Uses the signed-in cf command to make a key for this one bucket that lasts six hours, and deletes it at the end, so no key is stored.
set -euo pipefail
from="${1:?Give a file or folder}"; to="${2:?Give its name in the bucket}"
set -a; . "$(dirname "$0")/../../release.env"; set +a; bucket=tayelet-racer
until=$(date -u -v+6H +%Y-%m-%dT%H:%M:%SZ)
made=$(cf accounts tokens create --name "tayelet-racer upload" --expires-on "$until" --policies "$(jq -nc --arg r "com.cloudflare.edge.r2.bucket.${CLOUDFLARE_ACCOUNT_ID}_default_$bucket" \
  '[{effect:"allow",resources:{($r):"*"},permission_groups:[{id:"6a018a9f2fc74eb6b293b0c548f38b39"},{id:"2efd5506f9c8494dacb1fa10a3e7d5b6"}]}]')" 2>/dev/null) || { echo "Cloudflare did not make a key" >&2; exit 1; }
id=$(jq -r '(.result? // .).id' <<<"$made"); trap 'cf accounts tokens delete "$id" >/dev/null 2>&1 && echo "Key deleted" || echo "KEY NOT DELETED: cf accounts tokens delete $id" >&2' EXIT
export RCLONE_CONFIG_R2_TYPE=s3 RCLONE_CONFIG_R2_PROVIDER=Cloudflare RCLONE_CONFIG_R2_REGION=auto RCLONE_CONFIG_R2_NO_CHECK_BUCKET=true
export RCLONE_CONFIG_R2_ENDPOINT="https://$CLOUDFLARE_ACCOUNT_ID.r2.cloudflarestorage.com" RCLONE_CONFIG_R2_ACCESS_KEY_ID="$id"
RCLONE_CONFIG_R2_SECRET_ACCESS_KEY=$(jq -rj '(.result? // .).value' <<<"$made" | shasum -a 256 | cut -d' ' -f1); export RCLONE_CONFIG_R2_SECRET_ACCESS_KEY; unset made
sleep 5 # A new key takes a moment to work everywhere.
opts=(--retries 3 --transfers 8 --s3-chunk-size 64M --s3-upload-concurrency 8 --stats 20s --stats-one-line -v)
if [[ -d "$from" ]]; then rclone sync "$from" "r2:$bucket/$to" "${opts[@]}"; rclone check "$from" "r2:$bucket/$to" --one-way
else rclone copyto "$from" "r2:$bucket/$to" "${opts[@]}" --header-upload "Content-Type: application/x-apple-diskimage" --header-upload "Content-Disposition: attachment; filename=\"$(basename "$from")\"" --header-upload "Cache-Control: public, max-age=31536000, immutable"; rclone lsl "r2:$bucket/$to"; fi
