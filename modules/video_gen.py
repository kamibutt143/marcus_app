

def post_short_video_and_get_id(story: str, keyword: str, url: str = 'http://localhost:3123/api/short-video') -> str | None:
	"""Post the short-video request to the local API and return the videoId from the response.

	Args:
		story: Main story text for the scene.
		keyword: single search term to include in the scene's searchTerms.
		url: API endpoint to POST to.

	Returns:
		videoId string if present in response JSON, otherwise None.
	"""
	import requests, json

	payload = {
		"scenes": [
			{"text": story, "searchTerms": [keyword]}
		],
		"config": {
			"paddingBack": 1500, 
			"music": "chill", 
			"captionPosition": "bottom",
			"captionBackgroundColor": "yellow",
			"voice": "am_onyx",
			"orientation": "portrait",
			"musicVolume": "high"
		}
	}

	resp = requests.post(url, headers={'Content-Type': 'application/json'}, json=payload)
	try:
		data = resp.json()
	except Exception:
		return None

	# Try to extract videoId key
	vid = None
	if isinstance(data, dict):
		vid = data.get('videoId') or data.get('id') or data.get('video_id')

	return vid


