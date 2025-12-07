from flask import Flask, render_template, request, Response, stream_with_context
import requests
from flask_cors import CORS
from urllib.parse import urljoin, quote
import urllib3

# SSL/TLS සහතික (Certificate) සම්බන්ධ අනතුරු ඇඟවීම් නවත්වන්න
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

app = Flask(__name__)
# ඕනෑම තැනක සිට එන Request එකක් භාරගන්න (CORS Enable කිරීම)
CORS(app)

@app.route('/')
def index():
    # templates folder එකේ තියෙන index.html එක render කරන්න
    return render_template('index.html')

@app.route('/stream_proxy')
def stream_proxy():
    # URL එක ලබාගන්න
    video_url = request.args.get('url')
    
    if not video_url:
        return "Error: No URL provided", 400

    # බොරු User-Agent එකක් (Browser එකක් වගේ පෙනී සිටීමට)
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': '*/*',
        'Connection': 'keep-alive',
        # සමහර චැනල්ස් Referer එක බලනවා, ඒ නිසා Google දාමු
        'Referer': 'https://www.google.com/' 
    }

    try:
        # 1. ඔරිජිනල් වීඩියෝ ලින්ක් එකට Request එක යවන්න
        # stream=True කියන්නේ වීඩියෝ එක සම්පූර්ණයෙන් Download වෙනකම් ඉන්නේ නැතුව එන ටික එවන්න කියන එක
        req = requests.get(video_url, stream=True, headers=headers, verify=False, timeout=15)
        
        # content-type එක චෙක් කරලා බලමු මේක Playlist එකක්ද කියලා
        content_type = req.headers.get('Content-Type', '').lower()
        is_playlist = video_url.endswith('.m3u8') or 'mpegurl' in content_type or 'x-mpegurl' in content_type

        # 2. මේක Playlist (.m3u8) එකක් නම්, ඒක ඇතුලේ තියෙන ලින්ක් වෙනස් කරන්න ඕන
        if is_playlist:
            content = req.text
            base_url = video_url # Relative path හදන්න ඔරිජිනල් URL එක ඕන වෙනවා
            new_lines = []
            
            # පේළියෙන් පේළිය කියවන්න
            for line in content.splitlines():
                line = line.strip()
                # ලින්ක් එකක් නම් (හිස් නැති, # නැති)
                if line and not line.startswith('#'):
                    # 1. Relative Path එක Absolute Path එකක් කරන්න (උදා: chunk.ts -> http://site.com/chunk.ts)
                    absolute_url = urljoin(base_url, line)
                    
                    # 2. ඒක encode කරලා අපේ Proxy URL එකට සම්බන්ධ කරන්න
                    # දන් Browser එක ඉල්ලන්නේ: http://localhost:5000/stream_proxy?url=http://site.com/chunk.ts
                    proxied_url = f"{request.host_url}stream_proxy?url={quote(absolute_url)}"
                    
                    new_lines.append(proxied_url)
                else:
                    # ලින්ක් එකක් නෙවෙයි නම් (Metadata), වෙනසක් නොකර එකතු කරන්න
                    new_lines.append(line)
            
            # වෙනස් කරපු අලුත් Playlist එක Browser එකට යවන්න
            return Response('\n'.join(new_lines), content_type='application/vnd.apple.mpegurl')
        
        # 3. මේක වීඩියෝ කෑල්ලක් (.ts) නම්, කෙලින්ම යවන්න (Stream)
        else:
            # අනවශ්‍ය headers අයින් කරලා අවශ්‍ය ඒවා විතරක් යවමු
            excluded_headers = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
            response_headers = [(name, value) for (name, value) in req.headers.items()
                                if name.lower() not in excluded_headers]
            
            return Response(stream_with_context(req.iter_content(chunk_size=1024*10)),
                          headers=response_headers,
                          content_type=req.headers.get('content-type'))

    except Exception as e:
        print(f"Proxy Error: {e}")
        return f"Error fetching stream: {str(e)}", 500

if __name__ == '__main__':
    # Flask සර්වර් එක රන් කරන්න (Port 5000)
    app.run(debug=True, port=5000, host='0.0.0.0')