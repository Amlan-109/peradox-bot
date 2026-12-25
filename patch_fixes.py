def patch(path, pairs):
    t = open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:60], t.count(old))
        t = t.replace(old, new)
    open(path, "w", encoding="utf-8", newline="\n").write(t)
    print("patched", path)

# 1. Locale resolver: honour any valid chosen locale, not only 'custom'
patch("peradox/locales.py", [(
    '    if mode == "custom" and chosen in LOCALE_CODES:\n        return chosen',
    '    if chosen in LOCALE_CODES:\n        return chosen',
)])

# 2. Real identify URLs + generic React input selector
patch("peradox/transports.py", [
    ('_SEL_MBASIC = "input[name=\'identify_search_text_input\'], input[name=\'email\'], input#identify_email"',
     '_SEL_MBASIC = "input[type=\'text\'], input:not([type=\'hidden\'])"'),
    ('_SEL_LITE = "input[name=\'email\'], input[name=\'identify_search_text_input\']"',
     '_SEL_LITE = "input[type=\'text\'], input:not([type=\'hidden\'])"'),
    ('_SEL_OFFICIAL = "input#identify_search_text_input, input[name=\'email\']"',
     '_SEL_OFFICIAL = "input[type=\'text\'], input:not([type=\'hidden\'])"'),
    ('"mbasic": ("https://mbasic.facebook.com/recover/initiate", _SEL_MBASIC),',
     '"mbasic": ("https://mbasic.facebook.com/login/identify/?ctx=recover", _SEL_MBASIC),'),
    ('"lite": ("https://lite.facebook.com/recover/initiate", _SEL_LITE),',
     '"lite": ("https://lite.facebook.com/login/identify/?ctx=recover", _SEL_LITE),'),
    ('"official": ("https://www.facebook.com/recover/initiate", _SEL_OFFICIAL),',
     '"official": ("https://www.facebook.com/login/identify/?ctx=recover", _SEL_OFFICIAL),'),
    ('DEFAULT_TRANSPORT = "mbasic"', 'DEFAULT_TRANSPORT = "official"'),
])

# 3. French SMS hints + French submit labels
patch("peradox/services/messaging.py", [
    ('_SMS_HINTS = ("sent a code", "we sent", "enter the code", "code sent", "confirmation code")',
     '_SMS_HINTS = ("sent a code", "we sent", "enter the code", "code sent", "confirmation code",\n'
     '              "envoy", "code de confirmation", "saisissez le code", "code envoy", "entrez le code")'),
    ('    "xpath=//button[contains(., \'Continue\')]",',
     '    "xpath=//button[contains(., \'Continue\')]",\n'
     '    "xpath=//div[@role=\'button\'][contains(., \'Rechercher\')]",\n'
     '    "xpath=//button[contains(., \'Rechercher\')]",\n'
     '    "xpath=//div[@role=\'button\'][contains(., \'Continuer\')]",\n'
     '    "xpath=//button[contains(., \'Continuer\')]",\n'
     '    "xpath=//div[@role=\'button\'][contains(., \'Search\')]",'),
])

# 4. Default transport in config
patch("peradox/config.py", [
    ('os.getenv("DEFAULT_TRANSPORT", "mbasic")', 'os.getenv("DEFAULT_TRANSPORT", "official")'),
])
patch(".env", [("DEFAULT_TRANSPORT=mbasic", "DEFAULT_TRANSPORT=official")])
print("all done")