"""Compatibility imports for modules that still use the previous account module.

Use the same login, subject directory and in-memory AI settings as the sidebar.
Never keep a second copy of the API key here.
"""

from accounts import (
    account_dir, ai_key, browser_session, config, data_dir, identity, logout,
    lookup, model_name, remember_page, require_user, save_ai_setting, signin,
    temporary_ai_key,
)
