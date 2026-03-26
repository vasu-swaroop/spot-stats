#!/bin/bash

# Check if avatar_id is provided
if [ -z "$1" ]; then
    echo "Usage: $0 <avatar_id>"
    exit 1
fi

AVATAR_ID=$1

echo "Moving data for avatar: $AVATAR_ID"

# 1. Download from prod
echo "Downloading from prod..."
aws s3 cp --recursive "s3://ganos-prod-public-ap-south-1/avatars/$AVATAR_ID" "./$AVATAR_ID" --profile os_prod

# 2. Upload to dev
echo "Uploading to dev..."
aws s3 cp --recursive "./$AVATAR_ID" "s3://ganos-dev-public-ap-south-1/avatars/$AVATAR_ID" --profile os_dev

# 3. Cleanup local copy
echo "Cleaning up local data..."
rm -rf "./$AVATAR_ID"

echo "Done!"
