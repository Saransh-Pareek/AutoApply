#!/bin/bash
# Run once: bash setup.sh
# Sets your Anthropic API key permanently in your shell profile.

echo ""
echo "AutoApply Setup"
echo "───────────────"
echo ""
echo "You need an OpenAI API key. Get one at:"
echo "  https://platform.openai.com/api-keys"
echo ""
read -rsp "Paste your API key (sk-...): " APIKEY
echo ""

if [[ ! "$APIKEY" == sk-* ]]; then
  echo "That doesn't look like an OpenAI key (should start with sk-)"
  exit 1
fi

# Detect shell profile
PROFILE="$HOME/.zshrc"
[[ -f "$HOME/.bash_profile" ]] && PROFILE="$HOME/.bash_profile"

# Remove any old entry, add new one
grep -v "OPENAI_API_KEY" "$PROFILE" > /tmp/_profile_tmp && mv /tmp/_profile_tmp "$PROFILE"
echo "" >> "$PROFILE"
echo "export OPENAI_API_KEY='$APIKEY'" >> "$PROFILE"
export OPENAI_API_KEY="$APIKEY"

echo "Saved to $PROFILE"
echo ""
echo "Setup complete! Run your first auto-apply:"
echo "  cd ~/Desktop/AutoApply"
echo "  python3 run.py"
echo ""
echo "Or with all args:"
echo "  python3 run.py --company 'Deloitte Australia' \\"
echo "                 --role 'Data Analytics Intern' \\"
echo "                 --jd-file test_jd.txt \\"
echo "                 --portal 'https://www2.deloitte.com/...'"
