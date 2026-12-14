import time
import logging
import requests

logging.basicConfig(level=logging.INFO)

API_URL = "https://api.example.com/data"
API_KEY = ""

HEADERS = {
    "Authorization": f"Bearer {API_KEY}",
    "Content-Type": "application/json",
}

def fetch_data(method, endpoint, payload=None, params=None, retry=3):
    url = f"{API_URL}/{endpoint}"
    for attempt in range(1, retry + 1):
        try:
            logging.info(f"{method} request failed. Attempt {attempt} of {retry}...")
            response = requests.request(method, url, headers=HEADERS, params=params, json=payload)
            if response.ok:
                logging.info(f"{method} request successful")
                return response.json()
            else:
                logging.warning(f"{method} request failed with status code {response.status_code}: {response.text}")

        except requests.RequestException as e:
            logging.info(f"{method} request failed with exception: {e}")

        time.sleep(2 ** attempt)  # Exponential backoff


    logging.info(f"Maximum attempts reached for {method} request to {url}")
    return None

def list_resources(query_params=None):
    endpoint = "resources"
    return fetch_data("GET", endpoint, params=query_params)

def create_resource(data):
    endpoint = "resources"
    return fetch_data("POST", endpoint, payload=data)

def update_resource(resource_id, data):
    endpoint = f"resources/{resource_id}"
    return fetch_data("PUT", endpoint, payload=data)

def delete_resource(resource_id):
    endpoint = f"resources/{resource_id}"
    return fetch_data("DELETE", endpoint)


if __name__ == "__main__":

    list_resources = list_resources()
    print(f"List of resources: {list_resources}")

    new_resource = create_resource({"name": "New Resource", "value": 42})
    print(f"Created resource: {new_resource}")

    if new_resource:
        updated_resource = update_resource(new_resource.get("id"), {"name": "Updated Resource", "value": 84})
        print(f"Updated resource: {updated_resource}")
