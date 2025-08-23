#!/bin/bash

# 安全なゴミ箱ディレクトリ
TRASH_DIR="$(pwd)/.gemini_trash"

# ゴミ箱ディレクトリが存在しない場合は作成
mkdir -p "$TRASH_DIR"

# 削除対象のファイル/ディレクトリが指定されているか確認
if [ $# -eq 0 ]; then
  echo "Usage: $0 <file_or_directory_to_delete>"
  exit 1
fi

# 引数で渡されたすべてのファイル/ディレクトリをループ処理
for TARGET in "$@"; do
  # ターゲットが存在しない場合はエラー
  if [ ! -e "$TARGET" ]; then
    echo "Error: '$TARGET' not found."
    continue
  fi

  # タイムスタンプと元のファイル名で新しい名前を作成
  TIMESTAMP=$(date "+%Y%m%d%H%M%S")
  BASENAME=$(basename "$TARGET")
  TRASH_PATH="$TRASH_DIR/${TIMESTAMP}_${BASENAME}"

  # メタデータファイルを作成
  METADATA_FILE="$TRASH_DIR/${TIMESTAMP}_${BASENAME}.json"
  echo "{" > "$METADATA_FILE"
  echo "  \"original_path\": \"$(realpath "$TARGET")\"," >> "$METADATA_FILE"
  echo "  \"deleted_at\": \"$(date --iso-8601=seconds)\"" >> "$METADATA_FILE"
  echo "}" >> "$METADATA_FILE"

  # ファイル/ディレクトリをゴミ箱に移動
  mv "$TARGET" "$TRASH_PATH"

  echo "Moved '$TARGET' to '$TRASH_PATH'"
  echo "Metadata saved to '$METADATA_FILE'"
done