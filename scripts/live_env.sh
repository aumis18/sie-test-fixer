# Shared Serverless defaults for warmup.sh and run_live.sh.
# Source this file. It does not read or print API keys.
# An already-set model id is left alone.
export SIE_FIXER_SIE=real
export SIE_ENCODE_MODEL="${SIE_ENCODE_MODEL:-Snowflake/snowflake-arctic-embed-l-v2.0}"
export SIE_SCORE_MODEL="${SIE_SCORE_MODEL:-Qwen/Qwen3-Reranker-0.6B}"
export SIE_EXTRACT_MODEL="${SIE_EXTRACT_MODEL:-urchade/gliner_multi-v2.1}"
# Unset so sie-sdk uses https://api.superlinked.com. Set SIE_BASE_URL
# yourself after sourcing if you want a different host.
unset SIE_BASE_URL
