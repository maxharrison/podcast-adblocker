"""
Test R2 connection and permissions
"""

import asyncio
import os
import aioboto3


async def test_r2_connection():
    endpoint_url = os.environ.get("S3_ENDPOINT")
    access_key_id = os.environ.get("S3_ACCESS_KEY_ID")
    secret_access_key = os.environ.get("S3_SECRET_ACCESS_KEY")
    bucket_name = os.environ.get("S3_BUCKET_NAME")

    print("Testing R2 connection...")
    print(f"Endpoint: {endpoint_url}")
    print(f"Bucket: {bucket_name}")
    print(f"Access Key ID: {access_key_id[:10]}..." if access_key_id else "None")
    print()

    session = aioboto3.Session()

    try:
        async with session.client(
            "s3",
            endpoint_url=endpoint_url,
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
        ) as s3:
            print("✓ S3 client created successfully")

            # Test 1: List buckets
            print("\nTest 1: Listing buckets...")
            try:
                response = await s3.list_buckets()
                print(f"✓ Found {len(response['Buckets'])} bucket(s):")
                for bucket in response["Buckets"]:
                    print(f"  - {bucket['Name']}")
            except Exception as e:
                print(f"✗ Failed to list buckets: {e}")

            # Test 2: List objects in target bucket
            print(f"\nTest 2: Listing objects in bucket '{bucket_name}'...")
            try:
                response = await s3.list_objects_v2(Bucket=bucket_name, MaxKeys=5)
                if "Contents" in response:
                    print(f"✓ Found {len(response['Contents'])} object(s):")
                    for obj in response["Contents"][:5]:
                        print(f"  - {obj['Key']}")
                else:
                    print("✓ Bucket is empty")
            except Exception as e:
                print(f"✗ Failed to list objects: {e}")

            # Test 3: Upload a small test file
            print("\nTest 3: Uploading test file...")
            test_key = "test/connection_test.txt"
            test_content = b"R2 connection test"
            try:
                await s3.put_object(
                    Bucket=bucket_name,
                    Key=test_key,
                    Body=test_content,
                    ContentType="text/plain",
                )
                print(f"✓ Successfully uploaded: {test_key}")

                # Clean up test file
                print("\nTest 4: Deleting test file...")
                await s3.delete_object(Bucket=bucket_name, Key=test_key)
                print(f"✓ Successfully deleted: {test_key}")

            except Exception as e:
                print(f"✗ Failed to upload: {e}")
                print("\nError details:")
                print(f"  Type: {type(e).__name__}")
                if hasattr(e, "response"):
                    print(f"  Response: {getattr(e, 'response', None)}")

    except Exception as e:
        print(f"\n✗ Failed to create S3 client: {e}")
        return

    print("\n" + "=" * 60)
    print("CONNECTION TEST COMPLETE")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_r2_connection())
