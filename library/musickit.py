import os
import requests
import library.database as database
import time

import gridfs


class MusicKitAPI:
    def __init__(self, base_url=None, db_instance=None):
        self.base_url = base_url or "https://amdl.yyyywaiwai.com/api"
        self.itunes_base_url = "https://itunes.apple.com"
        self.db = db_instance or database.Database()

    def health(self):
        url = f"{self.base_url}/health"
        r = requests.get(url)
        r.raise_for_status()
        return r.json()

    def search(self, term, entity="song", country="jp", lang="ja_jp", limit=20):
        url = f"{self.itunes_base_url}/search"
        params = {
            "term": term,
            "entity": entity,
            "country": country,
            "lang": lang,
            "limit": limit,
        }
        r = requests.get(url, params=params)
        r.raise_for_status()
        return r.json()

    def lookup(self, id, entity="song", country="jp", lang="ja_jp"):
        url = f"{self.itunes_base_url}/lookup"
        params = {
            "id": id,
            "entity": entity,
            "country": country,
            "lang": lang,
        }
        r = requests.get(url, params=params)
        r.raise_for_status()
        return r.json()

    def track_download(self, track_id):
        """
        track_idからlookupでtrackViewUrlを取得し、ダウンロード・DB保存まで行う。
        """
        tracks_collection = self.db.get_collection("tracks")
        # 既存チェック
        existing = tracks_collection.find_one({"trackId": int(track_id)})
        if existing:
            print(f"track_id {track_id} already exists in DB.")
            return existing
        lookup = self.lookup(track_id, entity="song")
        if not lookup.get("results"):
            print(f"track_id {track_id} not found in lookup.")
            return None
        track_data = lookup["results"][0]
        trackViewUrl = track_data.get("trackViewUrl")
        if not trackViewUrl:
            print(f"trackViewUrl not found for track_id {track_id}.")
            return None
        try:
            download_info = self.download(trackViewUrl)
        except Exception as e:
            print(f"Download API error: {e}")
            return None
        # ダウンロードジョブ完了まで待機（無限ループ）
        while True:
            time.sleep(1)
            try:
                job = self.get_job(download_info["job"]["jobId"])
            except Exception as e:
                print(f"Job fetch error: {e}")
                break
            if job["status"] == "completed":
                file_info = job["files"][0]
                artist = file_info.get("artist", "UnknownArtist")
                album = file_info.get("album", "UnknownAlbum")
                # ファイル本体取得
                file_content = requests.get(
                    f"{self.base_url}{file_info['downloadUrl']}"
                ).content
                # GridFS保存
                fs = gridfs.GridFS(self.db.db)
                file_id = fs.put(
                    file_content,
                    filename=file_info["filename"],
                    artist=artist,
                    album=album,
                )
                # file_idのみ追加
                track_data["file_id"] = str(file_id)
                tracks_collection.insert_one(track_data)
                print(f"Saved to DB: file_id={file_id}, artist={artist}, album={album}")
                return track_data
            elif job["status"] in ["failed", "cancelled"]:
                print(f"Download job failed or cancelled: {job['status']}")
                break
        return None

    def preview(self, trackId=None, collectionId=None, limit=1):
        url = f"{self.base_url}/preview"
        params = {}
        if trackId:
            params["trackId"] = trackId
        if collectionId:
            params["collectionId"] = collectionId
            params["limit"] = limit
        r = requests.get(url, params=params)
        r.raise_for_status()
        return r.json()

    def download(
        self, url, targetFormat="original", includeLyrics=False, pushSubscription=None
    ):
        endpoint = f"{self.base_url}/download"
        payload = {
            "url": url,
            "targetFormat": targetFormat,
            "deliveryMode": "direct",
            "includeLyrics": includeLyrics,
        }
        if pushSubscription:
            payload["pushSubscription"] = pushSubscription
        r = requests.post(endpoint, json=payload)
        r.raise_for_status()
        return r.json()

    def download_batch(
        self,
        items,
        targetFormat="original",
        includeLyrics=False,
        existingJobId=None,
        language=None,
        storefront=None,
        pushSubscription=None,
    ):
        endpoint = f"{self.base_url}/download/batch"
        payload = {
            "items": [
                {"url": item} if isinstance(item, str) else item for item in items
            ],
            "targetFormat": targetFormat,
            "deliveryMode": "direct",
            "includeLyrics": includeLyrics,
        }
        if existingJobId:
            payload["existingJobId"] = existingJobId
        if language:
            payload["language"] = language
        if storefront:
            payload["storefront"] = storefront
        if pushSubscription:
            payload["pushSubscription"] = pushSubscription
        r = requests.post(endpoint, json=payload)
        r.raise_for_status()
        return r.json()

    def append_to_batch(
        self,
        job_id,
        items,
        targetFormat="original",
        includeLyrics=False,
        language=None,
        storefront=None,
        pushSubscription=None,
    ):
        endpoint = f"{self.base_url}/download/batch/{job_id}/append"
        payload = {
            "items": [
                {"url": item} if isinstance(item, str) else item for item in items
            ],
            "targetFormat": targetFormat,
            "deliveryMode": "direct",
            "includeLyrics": includeLyrics,
        }
        if language:
            payload["language"] = language
        if storefront:
            payload["storefront"] = storefront
        if pushSubscription:
            payload["pushSubscription"] = pushSubscription
        r = requests.post(endpoint, json=payload)
        r.raise_for_status()
        return r.json()

    def get_job(self, job_id):
        endpoint = f"{self.base_url}/jobs/{job_id}"
        r = requests.get(endpoint)
        r.raise_for_status()
        return r.json()

    def retry_job(self, job_id):
        endpoint = f"{self.base_url}/jobs/{job_id}/retry"
        r = requests.post(endpoint)
        r.raise_for_status()
        return r.json()

    def cancel_job(self, job_id):
        endpoint = f"{self.base_url}/jobs/{job_id}/cancel"
        r = requests.post(endpoint)
        r.raise_for_status()
        return r.json()

    def get_direct_job(self, job_id):
        endpoint = f"{self.base_url}/jobs/{job_id}/direct"
        r = requests.get(endpoint)
        r.raise_for_status()
        return r.json()

    def get_direct_file(self, job_id, token):
        endpoint = f"{self.base_url}/jobs/{job_id}/direct/files/{token}"
        r = requests.get(endpoint)
        r.raise_for_status()
        return r.content

    def delete_direct_file(self, job_id, token):
        endpoint = f"{self.base_url}/jobs/{job_id}/files/{token}"
        r = requests.delete(endpoint)
        if r.status_code != 204:
            r.raise_for_status()
        return True

    def get_direct_archive(self, job_id):
        endpoint = f"{self.base_url}/jobs/{job_id}/direct/archive"
        r = requests.get(endpoint)
        r.raise_for_status()
        return r.content

    def get_file(self, job_id, token):
        endpoint = f"{self.base_url}/jobs/{job_id}/files/{token}"
        r = requests.get(endpoint)
        r.raise_for_status()
        return r.content
