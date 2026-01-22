# Apple Music Downloader API (現在の利用方法)

このリポジトリのバックエンド FastAPI と Next.js プロキシ経由で利用する主要エンドポイントの整理です。  
`PYTHON_SERVICE_URL` が未指定の場合は `https://amdl.yyyywaiwai.com` を参照します。フロントエンドからは同一オリジンの `/api/...` を叩けば自動的にバックエンドへプロキシされます。

## 共通

- 認証なし。
- JSON リクエスト/レスポンス。
- `targetFormat`: `original | alac | mp3 | flac | wav`
- `deliveryMode`: `filebin | direct`（direct 時は最大曲数など UI 側で制限あり）
- `includeLyrics` (bool): LRC/TTML を同梱する場合に `true`。ロスレス（ALAC）でも取得可。
- `pushSubscription`: Web Push 用エンドポイントをそのまま渡す。
- Apple Music カタログ向け補助: `language`（例 `ja-JP`）、`storefront`（例 `jp`）は batch 時に指定可。エンティティ検索は iTunes Search API を使用。

## エンドポイント一覧 (バックエンド /v1)

主なステータスコード: 200/201=成功, 400=バリデーション, 404=未検出, 409=状態不整合, 410=期限切れ(direct), 500=内部エラー。
| Method | Path | 用途 | 主なリクエスト項目 | 主なレスポンス |
| --- | --- | --- | --- | --- |
| GET | `/health` | ヘルスチェック | なし | `{ status: "ok" }` |
| POST | `/download` | 単体ダウンロード開始 | `url`, `targetFormat`, `deliveryMode`, `includeLyrics`, `pushSubscription` | `job` (DownloadJob) |
| POST | `/download/batch` | 複数キューを新規ジョブで開始 | `items: [{url}]`, `targetFormat`, `deliveryMode`, `includeLyrics`, `existingJobId?`, `language?`, `storefront?`, `pushSubscription?` | `job` |
| POST | `/download/batch/{job_id}/append` | 既存バッチに追加 | 上記 batch と同一。`targetFormat`/`deliveryMode`/`includeLyrics` が元ジョブと一致しないと 400、ALAC ジョブや direct ジョブは 409/400 で拒否 | `job` |
| GET | `/jobs/{job_id}` | ジョブ状態参照 | なし | `job` |
| POST | `/jobs/{job_id}/retry` | 失敗曲の再試行 | なし | `job` |
| POST | `/jobs/{job_id}/cancel` | キャンセル | なし | `job` |
| GET | `/jobs/{job_id}/direct` | direct 配信ジョブの詳細 | なし | `job`（direct 用の `files` / 有効期限を含む） |
| GET | `/jobs/{job_id}/direct/files/{token}` | direct ファイル取得 | なし | ファイル本体 (`Content-Type` 推定) |
| DELETE | `/jobs/{job_id}/files/{token}` | direct ファイル削除 | なし | 204 |
| GET | `/jobs/{job_id}/direct/archive` | direct ファイル一括 ZIP | なし | zip |
| GET | `/jobs/{job_id}/files/{token}` | 互換エイリアス（上記と同等） | なし | ファイル本体 |

### DownloadRequest / BatchDownloadRequest 主要フィールド

```jsonc
{
    "url": "https://music.apple.com/jp/album/...",
    "targetFormat": "alac", // optional, default "original"
    "deliveryMode": "filebin", // optional, default "filebin"
    "includeLyrics": true, // optional, default false
    "language": "ja-JP", // batch時 optional
    "storefront": "jp", // batch時 optional
    "pushSubscription": {
        // optional
        "endpoint": "https://fcm.googleapis.com/fcm/send/...",
        "keys": { "p256dh": "...", "auth": "..." },
    },
}
```

Batch 版では `items: [{ "url": "<apple music url>" }, ...]` を指定し、`existingJobId` を渡すと同じ Filebin/bin に追記できます（形式・配信方式・歌詞設定が一致しないと失敗）。
対応 URL は Apple Music の曲/アルバム/プレイリスト。キュー単位で `targetFormat` などは全件共通です。

### DownloadJob 主なフィールド

- `jobId`, `status` (`pending|running|completed|failed|cancelled`)
- `targetFormat`, `includeLyrics`, `deliveryMode`
- `binId`, `binUrl`（filebin の場合）
- `files`: `{ filename, downloadUrl, sizeBytes, title?, artist?, album?, trackNumber?, discNumber?, durationSeconds? }[]`
    - `includeLyrics=true` かつ歌詞取得成功時、`.lrc` / `.ttml` / `.srt` などが同梱される。`deliveryMode=direct` の場合はトークン付き URL。
- `failed`: `{ name, reason, trackId?, attempts }[]`
- `currentItem`, `currentStage` (`download|upload`), `queuePosition`, `sourceName/sourceType/sourceId/sourceTrackCount`
- `directExpiresAt`, `directPagePath`（direct 時）
- `createdAt`, `updatedAt`

## Next.js プロキシ経由の利用

ブラウザや同一オリジンから呼ぶ際は `/api/...` を使用します。パスとペイロードはバックエンドと同じで、`downloadUrl` は Next 内部で `/api/direct/...` などに書き換え済みです。

- POST `/api/download`
- POST `/api/download/batch`
- POST `/api/download/batch/{jobId}/append`
- GET `/api/jobs/{jobId}`
- GET `/api/direct/{jobId}`（= `/jobs/{jobId}/direct`）
- ファイル取得: `downloadUrl` に含まれる `/api/direct/{jobId}/files/{token}` または `/api/jobs/{jobId}/files/{token}` をそのまま GET

他のファイル取得系はバックエンドの URL が `downloadUrl` に入るため、そのままリンクを開けば Next 経由で取得できます。

## 検索・プレビュー (Next.js 経由で iTunes API を呼び出し)

- GET `/api/search`
    - `term` (必須): 検索文字列
    - `entity`: `song` (既定) | `album`
    - `country`: ストアフロント (既定 `jp`)
    - `lang`: 返却言語 (既定 `ja_jp`)
    - `limit`: 1–50 (既定 20)
    - 戻り値: iTunes Search API の生 JSON (`results` 配列に track / collection 情報)
- GET `/api/preview`
    - `trackId` または `collectionId` (少なくとも一方必須)
    - `limit`: collectionId 使用時のみ、取得する曲数（既定 1）
    - 戻り値: `{ previewUrl }`。見つからない場合 404。

## 歌詞(LRC/TTML)に関する注意

- フロントで「LRC(歌詞ファイル)のダウンロードを有効化」にチェック → `includeLyrics: true` を送信。
- ロスレス(ALAC) でも同様に有効。バックエンドは alacdl に `ALACDL_SAVE_LRC_FILE=1` を渡して歌詞を保存・配布します。
- Filebin 配信時はアップロード後にバックエンドでローカル LRC を削除し、direct 配信時は保持したままトークン付きで提供します。
- direct 配信は最大 30 曲まで。`directExpiresAt` は既定 10 分後で、それ以降は 410 を返します。Filebin は Filebin 側 TTL（UI 表示上 7 日想定）。

## 代表的な呼び出し例

単体ダウンロード (LRC 付き、MP3):

```bash
curl -X POST http://localhost:8000/download \
  -H "Content-Type: application/json" \
  -d '{ "url":"https://music.apple.com/jp/album/.../123", "targetFormat":"mp3", "deliveryMode":"filebin", "includeLyrics":true }'
```

バッチ追加 (既存ジョブに追記):

```bash
curl -X POST http://localhost:8000/download/batch/abcd1234/append \
  -H "Content-Type: application/json" \
  -d '{ "items":[{"url":"https://music.apple.com/jp/playlist/.../999"}], "targetFormat":"original", "deliveryMode":"filebin", "includeLyrics":false }'
```
