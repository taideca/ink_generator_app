# 軽量なPython 3.13の公式イメージを使用
FROM python:3.13-slim

# 作業ディレクトリを設定
WORKDIR /app

# 依存ライブラリをインストール（キャッシュを無効化して軽量化）
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリのファイルをすべてコピー
COPY . .

# Cloud Runが指定するポート(8080)でサーバーを起動
# 環境変数 PORT がある場合はそれを優先し、なければ 8080 を使用
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
