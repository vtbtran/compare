import os
import yt_dlp
import threading

class BilibiliDownloader:
    def __init__(self, progress_callback=None, finished_callback=None, error_callback=None):
        self.progress_callback = progress_callback
        self.finished_callback = finished_callback
        self.error_callback = error_callback
        self.is_downloading = False

    def progress_hook(self, d):
        if d['status'] == 'downloading':
            percent = 0.0
            speed_str = d.get('_speed_str', 'N/A')
            
            try:
                # 1. Thử lấy từ _percent_str
                percent_str = d.get('_percent_str', '')
                if percent_str:
                    percent_str_clean = ''.join(c for c in percent_str if c.isdigit() or c == '.')
                    if percent_str_clean:
                        percent = float(percent_str_clean)
            except Exception:
                pass
            
            # 2. Nếu không có, tính từ byte (thường gặp khi dùng aria2c)
            if percent == 0.0:
                downloaded = d.get('downloaded_bytes', 0)
                total = d.get('total_bytes') or d.get('total_bytes_estimate') or 0
                if total > 0:
                    percent = (downloaded / total) * 100.0
            
            if self.progress_callback:
                self.progress_callback(percent, speed_str)
        elif d['status'] == 'finished':
            # Finished downloading one part, wait for merging
            if self.progress_callback:
                self.progress_callback(100.0, "Merging...")

    def download(self, url, save_path, browser_for_cookies=None, quality='best'):
        if self.is_downloading:
            if self.error_callback:
                self.error_callback("Đang có tiến trình tải xuống.")
            return

        self.is_downloading = True

        def run_download():
            ydl_opts = {
                'outtmpl': os.path.join(save_path, '%(title)s.%(ext)s'),
                'progress_hooks': [self.progress_hook],
                'merge_output_format': 'mp4',
                'retries': 20,
                'fragment_retries': 20,
                'retry_sleep': 3,
                'concurrent_fragment_downloads': 10,
                'external_downloader': 'aria2c',
                'external_downloader_args': ['-x', '16', '-s', '16', '-k', '5M', '--async-dns=false', '--enable-mmap=false'],
            }

            if quality in ['Cao nhất (4K/8K)', 'best']:
                ydl_opts['format'] = 'bestvideo+bestaudio/best'
            elif quality == '1080p':
                ydl_opts['format'] = 'bestvideo[height<=1080]+bestaudio/best[height<=1080]/best'
            elif quality == '720p':
                ydl_opts['format'] = 'bestvideo[height<=720]+bestaudio/best[height<=720]/best'

            if browser_for_cookies and browser_for_cookies.lower() != 'none':
                if browser_for_cookies.endswith('.txt') or os.path.isfile(browser_for_cookies):
                    ydl_opts['cookiefile'] = browser_for_cookies
                else:
                    ydl_opts['cookiesfrombrowser'] = (browser_for_cookies.lower(),)

            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                if self.finished_callback:
                    self.finished_callback()
            except Exception as e:
                if self.error_callback:
                    self.error_callback(str(e))
            finally:
                self.is_downloading = False

        thread = threading.Thread(target=run_download)
        thread.daemon = True
        thread.start()

if __name__ == "__main__":
    # Test
    def prog(p, s):
        print(f"Progress: {p}%, Speed: {s}")
    def fin():
        print("Done!")
    def err(e):
        print(f"Error: {e}")
        
    dl = BilibiliDownloader(progress_callback=prog, finished_callback=fin, error_callback=err)
    # dl.download("https://www.bilibili.tv/en/video/...", "./", browser_for_cookies="chrome")
