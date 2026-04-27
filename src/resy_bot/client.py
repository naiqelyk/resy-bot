from __future__ import annotations

import httpx


class ResyAPIError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message
        super().__init__(f"Resy API error {status_code}: {message}")


class ResyClient:
    BASE = "https://api.resy.com"

    def __init__(self, api_key: str, auth_token: str = ""):
        headers = {"Authorization": f'ResyAPI api_key="{api_key}"'}
        if auth_token:
            headers["X-Resy-Auth-Token"] = auth_token
            headers["X-Resy-Universal-Auth-Token"] = auth_token
        self._http = httpx.Client(
            base_url=self.BASE,
            headers=headers,
            timeout=httpx.Timeout(5.0, connect=3.0),
        )

    def close(self):
        self._http.close()

    def _raise_for_status(self, resp: httpx.Response) -> None:
        if resp.is_success:
            return
        try:
            body = resp.json()
            message = body.get("message", resp.text)
        except Exception:
            message = resp.text
        raise ResyAPIError(resp.status_code, message)

    def login(self, email: str, password: str) -> dict:
        resp = self._http.post(
            "/3/auth/password",
            data={"email": email, "password": password},
        )
        self._raise_for_status(resp)
        return resp.json()

    def search(self, query: str) -> list[dict]:
        resp = self._http.post(
            "/3/venuesearch/search",
            json={"query": query},
        )
        self._raise_for_status(resp)
        data = resp.json()
        return data.get("search", {}).get("hits", [])

    def find_slots(self, venue_id: int, date: str, party_size: int) -> list[dict]:
        resp = self._http.get(
            "/4/find",
            params={
                "venue_id": venue_id,
                "day": date,
                "party_size": party_size,
                "lat": 0,
                "long": 0,
            },
        )
        self._raise_for_status(resp)
        data = resp.json()
        results = data.get("results", {})
        venues = results.get("venues", [])
        if not venues:
            return []
        return venues[0].get("slots", [])

    def get_details(self, config_token: str, date: str, party_size: int) -> dict:
        resp = self._http.get(
            "/3/details",
            params={
                "config_id": config_token,
                "day": date,
                "party_size": party_size,
            },
        )
        self._raise_for_status(resp)
        return resp.json()

    def book(self, book_token: str, payment_method_id: int) -> dict:
        import json

        resp = self._http.post(
            "/3/book",
            data={
                "book_token": book_token,
                "struct_payment_method": json.dumps({"id": payment_method_id}),
            },
        )
        self._raise_for_status(resp)
        return resp.json()
