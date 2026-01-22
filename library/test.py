import musickit, json, time, requests, os
from database import Database
import gridfs

musickit = musickit.MusicKitAPI()
print(musickit.track_download("1796981625"))
