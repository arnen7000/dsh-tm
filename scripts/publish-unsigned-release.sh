#!/usr/bin/env bash
set -euo pipefail

assets_dir=$1
[[ "$RELEASE_VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
tag="v$RELEASE_VERSION"
api="repos/$GH_REPO"
[[ "$(gh api "$api/commits/main" --jq .sha)" == "$GITHUB_SHA" ]]
[[ "$(cat VERSION)" == "$RELEASE_VERSION" ]]
notes="$PWD/release-notes.md"
cat > "$notes" <<'EOF'
## Downloads / 下载

Windows x64: portable ZIP. Mac: arm64 for Apple Silicon, x64 for Intel. The Mac bundles use ad hoc signing and have no Apple notarization.

Windows x64 下载便携版 ZIP。Apple Silicon 选择 arm64，Intel Mac 选择 x64。Mac 包使用临时签名，尚未进行 Apple 公证。

## Changes / 变更
EOF
awk -v heading="## [$RELEASE_VERSION]" '
    $0 == heading { found = 1; next }
    found && /^## / { exit }
    found { print }
    END { if (!found) exit 1 }
' CHANGELOG.md >> "$notes"
printf '\n## Verification / 验证\n\n' >> "$notes"
printf '%s\n\n' 'CI covered the Windows x64 checks and portable smoke test, plus macOS 15 arm64 and x64 package tests. See the macOS guide for physical hardware and manual GUI coverage.' >> "$notes"
printf '[CI run / 构建与测试](%s/%s/actions/runs/%s) · [macOS guide / 使用与验收说明](%s/%s/blob/%s/docs/macos.md)\n' \
    "$GITHUB_SERVER_URL" "$GH_REPO" "$GITHUB_RUN_ID" "$GITHUB_SERVER_URL" "$GH_REPO" "$tag" >> "$notes"
printf '\n## SHA-256\n' >> "$notes"

cd "$assets_dir"
packages=("dsh-tm-$RELEASE_VERSION-portable.zip"
          "DSH-TM-$RELEASE_VERSION-macos-arm64-unsigned.zip"
          "DSH-TM-$RELEASE_VERSION-macos-x64-unsigned.zip")
assets=()
for zip in "${packages[@]}"; do
    sha256sum --check --strict "$zip.sha256"
    printf '\n- `%s` `%s`\n' "$zip" "$(sha256sum "$zip" | cut -d ' ' -f 1)" >> "$notes"
    assets+=("$zip" "$zip.sha256")
done

if ! gh api "$api/git/ref/tags/$tag" --silent 2>/dev/null; then
    tag_object=$(gh api "$api/git/tags" --method POST \
        -f tag="$tag" -f message="Release $tag" -f object="$GITHUB_SHA" -f type=commit --jq .sha)
    gh api "$api/git/refs" --method POST -f ref="refs/tags/$tag" -f sha="$tag_object" --silent
fi
[[ "$(gh api "$api/commits/$tag" --jq .sha)" == "$GITHUB_SHA" ]]

release_id=$(gh api "$api/releases" --paginate --jq ".[] | select(.tag_name == \"$tag\") | .id")
if [[ -z "$release_id" ]]; then
    gh release create "$tag" --verify-tag --title "$tag" --notes-file "$notes" --draft
    release_id=$(gh api "$api/releases" --paginate --jq ".[] | select(.tag_name == \"$tag\") | .id")
fi
[[ "$release_id" =~ ^[0-9]+$ ]]
[[ "$(gh api "$api/releases/$release_id" --jq .draft)" == true ]]
gh release upload "$tag" "${assets[@]}" --clobber

uploaded=$(gh api "$api/releases/$release_id/assets")
for asset in "${assets[@]}"; do
    digest=$(sha256sum "$asset" | cut -d ' ' -f 1)
    jq -e --arg name "$asset" --arg digest "sha256:$digest" \
        'any(.[]; .name == $name and .state == "uploaded" and .digest == $digest)' \
        <<< "$uploaded" >/dev/null
done
[[ "$(gh api "$api/commits/main" --jq .sha)" == "$GITHUB_SHA" ]]
gh release edit "$tag" --draft=false --latest
