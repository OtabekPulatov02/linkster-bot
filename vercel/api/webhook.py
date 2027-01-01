import json, os, sys, time
from http.server import BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import core
from core import T, tg, clean_url, lang_of


def handle_business(u):
    import ig
    if "business_connection" in u:
        c = u["business_connection"]
        owner = c.get("user") or {}
        lang = lang_of(owner)
        uid = c.get("user_chat_id") or owner.get("id")
        if not c.get("is_enabled"):
            key = "biz_off"
        else:
            key = "biz_on" if core.biz_can_reply(c) else "biz_noreply"
        core.log("business_" + ("on" if c.get("is_enabled") else "off"), owner.get("id"), lang=lang, source="business",
                 **core.who(owner))
        if uid:
            tg("sendMessage", chat_id=uid, text=T[lang][key], parse_mode="HTML")
            if c.get("is_enabled"):
                biz_rights_warn(c, lang, force=True)
        return
    m = u["business_message"]
    bc = m.get("business_connection_id")
    if m.get("sender_business_bot") or (m.get("from") or {}).get("is_bot"):
        return
    text = m.get("text") or m.get("caption") or ""
    url, kind = clean_url(text)
    if not url or (kind == "ig" and not (ig.shortcode(url) or ig.story_target(url))):   # profiles etc. are skipped
        return
    conn = (tg("getBusinessConnection", business_connection_id=bc).get("result") or {})
    owner = conn.get("user") or {}
    if not conn.get("is_enabled") or not core.biz_can_reply(conn):
        return
    lang = lang_of(owner)
    biz_rights_warn(conn, lang)
    sender = (m.get("from") or {}).get("id")
    if sender != owner.get("id") and core.biz_only_mine(owner.get("id")):
        return    # the owner chose: only links they send themselves
    core.log("link", owner.get("id"), lang=lang, platform=kind, fmt="mp4", source="business", **core.who(owner))
    core.kick_worker({"mode": "business", "bc": bc, "chat_id": m["chat"]["id"], "reply_to": m["message_id"],
                      "url": url, "owner": owner.get("id"), "lang": lang})


RIGHTS_RU = {"can_read_messages": None, "can_reply": None,     # needed
             "can_delete_sent_messages": "удалять свои сообщения", "can_delete_all_messages": "удалять любые сообщения",
             "can_edit_name": "менять имя", "can_edit_bio": "менять био", "can_edit_profile_photo": "менять фото профиля",
             "can_edit_username": "менять username", "can_change_gift_settings": "настройки подарков",
             "can_view_gifts_and_stars": "видеть подарки и звёзды", "can_convert_gifts_to_stars": "обменивать подарки на звёзды",
             "can_transfer_and_upgrade_gifts": "передавать подарки", "can_transfer_stars": "переводить звёзды",
             "can_manage_stories": "управлять историями"}


def biz_rights_warn(conn, lang, force=False):
    """The bot only needs 'reply to messages'. Any extra right granted to it is a risk the owner took for
    nothing: name them and say where to switch them off (at most once a day, or right on connecting)."""
    r = conn.get("rights")
    if not isinstance(r, dict):
        return
    extra = [RIGHTS_RU.get(k) or k for k, v in r.items() if v and RIGHTS_RU.get(k, k)]
    owner = (conn.get("user") or {}).get("id")
    if not extra or not owner:
        return
    k = f"biz_rights_warned:{owner}"
    last = float((core.kv_get(k) or {}).get("v") or 0)
    if not force and time.time() - last < 24 * 3600:
        return
    core.kv_set(k, str(time.time()))
    tg("sendMessage", chat_id=conn.get("user_chat_id") or owner, parse_mode="HTML",
       text=T[lang]["biz_rights"].format(rights=", ".join(extra)))


def handle_cookie_upload(m, doc):
    import requests
    chat = m["chat"]["id"]
    if (doc.get("file_size") or 0) > 512 * 1024:
        return tg("sendMessage", chat_id=chat, text="Файл слишком большой для cookies.txt.")
    f = (tg("getFile", file_id=doc["file_id"]).get("result") or {}).get("file_path")
    if not f:
        return tg("sendMessage", chat_id=chat, text="Не смог скачать файл, пришли ещё раз.")
    text = requests.get(f"https://api.telegram.org/file/bot{core.TOKEN}/{f}", timeout=15).text
    body, st = core.filter_cookies(text)
    # the file is a login session: remove it from the chat right away
    tg("deleteMessage", chat_id=chat, message_id=m["message_id"])
    if not (st["yt"] or st["ig"]):
        return tg("sendMessage", chat_id=chat, text="В файле нет cookies входа YouTube или Instagram. "
                                                    "Нужен cookies.txt, выгруженный после входа в аккаунт.")
    # merge: a file with only Instagram cookies must not wipe the stored YouTube ones (and vice versa)
    old = (core.kv_get("cookies") or {}).get("v") or ""
    keep = [l for l in old.splitlines() if l.strip() and not l.startswith("#")
            and not (st["yt"] and ("youtube.com" in l.split("\t")[0] or "google.com" in l.split("\t")[0]))
            and not (st["ig"] and "instagram.com" in l.split("\t")[0])]
    new = [l for l in body.splitlines() if l.strip() and not l.startswith("# Netscape")]
    body = "# Netscape HTTP Cookie File\n" + "\n".join(keep + new) + "\n"
    new_yt = st["yt"]
    st["yt"] = st["yt"] or "youtube.com" in "".join(keep)
    st["ig"] = st["ig"] or "instagram.com" in "".join(keep)
    if not core.kv_set("cookies", body):
        return tg("sendMessage", chat_id=chat, text="Не смог сохранить cookies, база недоступна. Попробуй позже.")
    if new_yt:
        core.kv_set("yt_born", str(__import__("time").time()))   # to report how long these cookies lived
        core.kv_set("yt_rotate", "{}")                            # refresh right away on the health check
    tg("sendMessage", chat_id=chat, text=(f"🍪 Принял cookies: YouTube — {'да' if st['yt'] else 'нет'}, "
                                          f"Instagram — {'да' if st['ig'] else 'нет'}"
                                          + (f", автопродление — {'да' if st['g'] else 'нет (нужен Export All Cookies)'}"
                                             if st["yt"] else "") + ". Файл из чата удалил.\n"
                                          "Проверяю…"))
    core.kick_worker({"mode": "health", "notify_ok": True})


AD_HELP = ("Реклама после скачивания:\n"
           "<code>/ad_set id | текст | кнопка | https://ссылка | 2027-01-31 | 5000</code>\n"
           "(дата окончания и лимит показов за 7 дней — необязательны)\n"
           "<code>/ad_off</code> — выключить, <code>/ad_stats</code> — статистика")


def handle_ad_admin(chat, text):
    import json as _j
    if text.startswith("/ad_off"):
        ad = core.ad_get() or {}
        ad["on"] = False
        core.kv_set("ad_slot", _j.dumps(ad, ensure_ascii=False))
        return tg("sendMessage", chat_id=chat, text="⏸ Реклама выключена.")
    if text.startswith("/ad_stats"):
        st, ad = core.growth_stats(), core.ad_get()
        v, c = st.get("ad_views7", 0), st.get("ad_clicks7", 0)
        state = (f"«{ad['id']}» {'включена' if ad.get('on') else 'выключена'}, до {ad.get('until') or '∞'}, "
                 f"лимит {ad.get('cap') or '∞'}") if ad else "не задана"
        return tg("sendMessage", chat_id=chat, text=f"📢 Реклама: {state}\nЗа 7 дней: {v} показов, {c} кликов"
                  + (f", CTR {100 * c / v:.1f}%" if v else ""))
    parts = [p.strip() for p in text.split(maxsplit=1)[1].split("|")] if " " in text else []
    if len(parts) < 4 or not parts[3].startswith("https://"):
        return tg("sendMessage", chat_id=chat, text=AD_HELP, parse_mode="HTML")
    ad = {"id": parts[0][:40], "text": parts[1][:200], "btn": parts[2][:40], "url": parts[3], "on": True,
          "until": parts[4] if len(parts) > 4 and parts[4] else None,
          "cap": int(parts[5]) if len(parts) > 5 and parts[5].isdigit() else None}
    core.kv_set("ad_slot", _j.dumps(ad, ensure_ascii=False))
    tg("sendMessage", chat_id=chat, text=f"✅ Реклама «{ad['id']}» включена. Так её увидят после скачивания:\n\n"
       f"✅ Готово! …\n\n📢 {ad['text']}", reply_markup={"inline_keyboard": [[{"text": ad["btn"], "url": ad["url"]}]]})


def handle_inline(q):
    """@linkster_bot <link> in any chat: Instagram media straight from Instagram's CDN, sent 'via @linkster_bot'."""
    import ig
    lang = lang_of(q.get("from") or {})
    tx = T[lang]
    button = {"text": tx["inline_open"], "start_parameter": f"inline_{(q.get('from') or {}).get('id', '')}"}
    url, kind = clean_url(q.get("query") or "")
    results = []
    uid = (q.get("from") or {}).get("id")
    if not url and (q.get("query") or "").strip().lower() in ("", "share"):
        # the designed invite card: picture + text + one button; the invite code hides behind the button
        results.append({"type": "photo", "id": "share", "photo_file_id": core.share_photo_id(),
                        "title": tx["share_card_title"], "description": tx["share_card_desc"],
                        "caption": tx["share_card"], "parse_mode": "HTML",
                        "reply_markup": {"inline_keyboard": [[{"text": tx["share_open"],
                                                                "url": core.invite_link(uid or 0)}]]}})
        core.log("share_card", uid, lang=lang)
        return tg("answerInlineQuery", inline_query_id=q["id"], results=results, cache_time=0, is_personal=True,
                  button=button)
    if kind == "ig" and (ig.shortcode(url) or ig.story_target(url)):
        try:
            params = {"quiet": True, "no_warnings": True, "skip_download": True, "socket_timeout": 15}
            ck = core.cookies_file()
            if ck:
                params["cookiefile"] = ck
            px = core.proxy()
            res = ig.fetch_story(url, ck, px) if ig.story_target(url) else ig.fetch(url, ck, params, px)
            for n, it in enumerate(res["items"][:10]):
                base = {"id": f"{n}", "caption": "📥 @linkster_bot", "title": tx["inline_title"]}
                if it["type"] == "video":
                    results.append({**base, "type": "video", "video_url": it["url"], "mime_type": "video/mp4",
                                    "thumbnail_url": it.get("thumb") or it["url"]})
                else:
                    results.append({**base, "type": "photo", "photo_url": it["url"], "thumbnail_url": it["url"]})
            core.log("link", (q.get("from") or {}).get("id"), lang=lang, platform="ig", fmt="mp4", source="inline",
                     **core.who(q.get("from")))
        except Exception as e:
            print("inline ig failed", repr(e)[:300])
    elif kind == "yt" and core.yt_id(url):
        vid = core.yt_id(url)
        fid = core.yt_cached(vid)
        if fid:   # seen before: answer instantly with the video itself
            results.append({"type": "video", "id": f"ytc:{vid}", "video_file_id": fid, "title": tx["inline_title"],
                            "caption": "📥 @linkster_bot"})
        else:     # placeholder; the worker swaps it for the video once it is sent
            results.append({"type": "article", "id": f"yt:{vid}", "title": tx["iy_title"], "description": tx["iy_desc"],
                            "input_message_content": {"message_text": tx["iy_wait"]},
                            "reply_markup": {"inline_keyboard": [[{"text": tx["iy_btn"], "callback_data": f"iy:{vid}"}]]}})
        core.log("link", (q.get("from") or {}).get("id"), lang=lang, platform="yt", fmt="mp4", source="inline",
                 **core.who(q.get("from")))
    if not url:
        button = {"text": tx["inline_help"], "start_parameter": "inline_help"}
    tg("answerInlineQuery", inline_query_id=q["id"], results=results, cache_time=10 if kind == "yt" else 300,
       is_personal=False, button=button)


def handle_group(m, text):
    """In groups: answer Instagram/YouTube links with the media itself, as the bot (signed @linkster_bot)."""
    import ig
    if text.startswith("/start"):
        return tg("sendMessage", chat_id=m["chat"]["id"], text=T[lang_of(m["from"])]["group_hi"])
    if m.get("via_bot") or (m.get("from") or {}).get("is_bot"):
        return
    lang = lang_of(m["from"])
    for url, kind in core.all_urls(text, limit=3):
        if kind == "ig" and not (ig.shortcode(url) or ig.story_target(url)):
            continue
        core.log("link", m["from"]["id"], lang=lang, platform=kind, fmt="mp4", source="group", **core.who(m["from"]))
        core.kick_worker({"mode": "business", "bc": None, "chat_id": m["chat"]["id"], "reply_to": m["message_id"],
                          "url": url, "owner": m["from"]["id"], "lang": lang, "source": "group"})


def handle(u):
    if "business_connection" in u or "business_message" in u:
        return handle_business(u)
    if "inline_query" in u:
        return handle_inline(u["inline_query"])
    if "chosen_inline_result" in u:
        cr = u["chosen_inline_result"]
        rid, iid = cr.get("result_id", ""), cr.get("inline_message_id")
        if rid.startswith("yt:") and iid:
            core.kick_worker({"mode": "inline_yt", "inline_id": iid, "vid": rid[3:], "lang": lang_of(cr.get("from") or {}),
                              "uid": (cr.get("from") or {}).get("id")})
        return
    if "pre_checkout_query" in u:          # Stars donation: always accept, there is nothing to reserve
        pq = u["pre_checkout_query"]
        ok = str(pq.get("invoice_payload", "")).startswith("sup:") and pq.get("currency") == "XTR"
        return tg("answerPreCheckoutQuery", pre_checkout_query_id=pq["id"], ok=ok,
                  **({} if ok else {"error_message": "Unknown payment"}))
    if "callback_query" in u:
        cq = u["callback_query"]
        msg = cq.get("message") or {}
        lang = core.user_lang(cq["from"])
        data = cq.get("data", "")
        if data.startswith("m:") and msg:
            # feature menu: pages replace each other in the same message, so the chat doesn't fill up
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            t_, kb_ = core.menu_page(data[2:], lang)
            r_ = tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], text=t_,
                    parse_mode="HTML", reply_markup=kb_, disable_web_page_preview=True)
            if not r_.get("ok") and "not modified" not in str(r_.get("description")):
                tg("sendMessage", chat_id=msg["chat"]["id"], text=t_, parse_mode="HTML", reply_markup=kb_)
            return
        if data.startswith("lang:") and data[5:] in T:
            core.set_user_lang(cq["from"]["id"], data[5:])
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            if msg:
                tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], text=T[data[5:]]["lang_set"])
            return tg("sendMessage", chat_id=cq["from"]["id"], text=T[data[5:]]["start"], parse_mode="HTML")
        if data.startswith("fs:") and msg:
            # 🎵 Full song under a reel's MP3
            it = core.link_get(data[3:])
            if not it or not str(it.get("url", "")).startswith("song:"):
                return tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["expired"], show_alert=True)
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            chat_id = msg["chat"]["id"]
            tg("editMessageReplyMarkup", chat_id=chat_id, message_id=msg["message_id"], reply_markup={"inline_keyboard": []})
            st = tg("sendMessage", chat_id=chat_id, text=T[lang]["queue"], reply_to_message_id=msg["message_id"])
            sid = (st.get("result") or {}).get("message_id")
            if sid:
                core.log("link", chat_id, lang=lang, platform="yt", fmt="mp3", source="bot", detail="full song")
                core.kick_worker({"mode": "song", "chat_id": chat_id, "msg_id": sid, "song": it["url"][5:], "lang": lang})
            return
        if data.startswith(("m3:", "rt:")) and msg:
            # 🎵 MP3 under a video, or 🔄 Retry under an error: the link is behind a short id
            parts = data.split(":")
            it = core.link_get(parts[1])
            if not it:
                return tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["expired"], show_alert=True)
            fmt = "mp3" if parts[0] == "m3" else (parts[2] if len(parts) > 2 and parts[2] in ("mp3", "mp4") else "mp4")
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            chat_id = msg["chat"]["id"]
            if parts[0] == "rt":
                # the error message itself becomes the progress message again
                tg("editMessageText", chat_id=chat_id, message_id=msg["message_id"], text=T[lang]["queue"])
                sid, reply_to = msg["message_id"], (msg.get("reply_to_message") or {}).get("message_id")
            else:
                st = tg("sendMessage", chat_id=chat_id, text=T[lang]["queue"], reply_to_message_id=msg["message_id"])
                sid, reply_to = (st.get("result") or {}).get("message_id"), msg["message_id"]
                if not sid:
                    return
            core.log("link", chat_id, lang=lang, platform=clean_url(it["url"])[1], fmt=fmt, source="bot",
                     detail=("retry" if parts[0] == "rt" else "mp3 button"), **core.who(cq.get("from")))
            return core.kick_worker({"chat_id": chat_id, "msg_id": sid, "url": it["url"], "fmt": fmt, "lang": lang,
                                     "reply_to": reply_to})
        if data == "sup":
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            core.log("support_open", cq["from"]["id"], lang=lang)
            return core.support_ask(cq["from"]["id"], lang)
        if data.startswith("sup:") and data[4:].isdigit() and int(data[4:]) in core.SUP_AMOUNTS:
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            return core.support_invoice(cq["from"]["id"], lang, int(data[4:]))
        if data.startswith("rate:") and data[5:].isdigit():
            k, uid = int(data[5:]), cq["from"]["id"]
            core.log("rating", uid, lang=lang, detail=str(k), **core.who(cq.get("from")))
            tg("answerCallbackQuery", callback_query_id=cq["id"], text="⭐" * k)
            if msg:
                tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"],
                   text=T[lang]["rate_hi"] if k >= 4 else T[lang]["rate_lo"],
                   reply_markup=core.share_kb(lang, uid) if k >= 4 else None)
            if k <= 3:
                core.kv_set(f"await_fb:{uid}", "1")
            if core.admin_id():
                f = cq.get("from") or {}
                name, nick = core.ucode(uid), ""
                tg("sendMessage", chat_id=core.admin_id(), text=f"{'⭐' * k} оценка от {name}")
            return
        if data == "promo:off":
            core.promo_opt(cq["from"]["id"], off=True)
            tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["promo_off"], show_alert=True)
            if msg:
                tg("editMessageReplyMarkup", chat_id=msg["chat"]["id"], message_id=msg["message_id"],
                   reply_markup={"inline_keyboard": []})
            return
        if data.startswith("iy:") and cq.get("inline_message_id"):
            tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["iy_wait"])
            core.kick_worker({"mode": "inline_yt", "inline_id": cq["inline_message_id"], "vid": data[3:], "lang": lang,
                              "uid": cq["from"]["id"]})
            return
        if data.startswith("rq:") and msg:
            it = core.retry_take(data[3:])
            if not it:
                return tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["expired"], show_alert=True)
            tg("answerCallbackQuery", callback_query_id=cq["id"])
            tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], text=T[lang]["queue"])
            core.log("link", msg["chat"]["id"], lang=lang, platform=clean_url(it["url"])[1], fmt=it["fmt"],
                     source="bot", detail="retry", **core.who(cq.get("from")))
            core.kick_worker({"chat_id": msg["chat"]["id"], "msg_id": msg["message_id"], "url": it["url"],
                              "fmt": it["fmt"], "lang": it.get("lang", lang)})
            return
        if not data.startswith("d:") or not msg:
            return tg("answerCallbackQuery", callback_query_id=cq["id"])
        parts = data.split(":")
        fmt = "mp3" if parts[1:2] == ["mp3"] else "mp4"
        if len(parts) > 2 and parts[2]:          # one of several links in a message: the link is behind an id
            url = (core.link_get(parts[2]) or {}).get("url")
            kind = clean_url(url)[1] if url else None
        else:
            src = (msg.get("reply_to_message") or {}).get("text") or (msg.get("reply_to_message") or {}).get("caption") or ""
            url, kind = clean_url(src)
        if not url:
            tg("answerCallbackQuery", callback_query_id=cq["id"], text=T[lang]["expired"], show_alert=True)
            return
        tg("answerCallbackQuery", callback_query_id=cq["id"])
        tg("editMessageText", chat_id=msg["chat"]["id"], message_id=msg["message_id"], text=T[lang]["queue"])
        core.log("link", msg["chat"]["id"], lang=lang, platform=kind, fmt=fmt, source="bot", **core.who(cq.get("from")))
        link_id = (msg.get("reply_to_message") or {}).get("message_id")
        core.kick_worker({"chat_id": msg["chat"]["id"], "msg_id": msg["message_id"], "url": url, "fmt": fmt, "lang": lang,
                          "reply_to": link_id})
        return
    m = u.get("message") or {}
    if not m or "from" not in m:
        return
    chat = m["chat"]["id"]
    lang = core.user_lang(m["from"]) if m["chat"].get("type") == "private" else lang_of(m["from"])
    doc = m.get("document")
    if doc and m["from"]["id"] == core.admin_id() and m["chat"]["type"] == "private":
        return handle_cookie_upload(m, doc)
    sp = m.get("successful_payment")
    if sp:
        stars = sp.get("total_amount")
        core.log("donation", m["from"]["id"], lang=lang, detail=f"{stars} XTR {sp.get('telegram_payment_charge_id', '')}"[:200],
                 **core.who(m["from"]))
        tg("sendMessage", chat_id=chat, text=T[lang]["sup_thanks"])
        if core.admin_id():
            fu = m["from"]
            tg("sendMessage", chat_id=core.admin_id(), text=f"⭐ Донат {stars} звёзд от {core.ucode(fu['id'])}")
        return
    text = m.get("text") or m.get("caption") or ""
    if m["chat"].get("type") in ("group", "supergroup"):
        return handle_group(m, text)
    if text.startswith(("/support", "/donate")):
        core.support_ask(chat, lang)
        return core.log("support_open", m["from"]["id"], lang=lang)
    if text.startswith("/lang"):
        kb = {"inline_keyboard": [[{"text": "🇷🇺 Русский", "callback_data": "lang:ru"},
                                   {"text": "🇺🇿 O'zbek", "callback_data": "lang:uz"},
                                   {"text": "🇬🇧 English", "callback_data": "lang:en"}]]}
        return tg("sendMessage", chat_id=chat, text=T[lang]["lang_ask"], reply_markup=kb)
    if text.startswith(("/biz_mine", "/biz_all")):
        mine = text.startswith("/biz_mine")
        core.kv_set(f"biz_mine:{m['from']['id']}", "1" if mine else "")
        return tg("sendMessage", chat_id=chat, parse_mode="HTML", text=T[lang]["biz_mine_on" if mine else "biz_all_on"])
    if text.startswith("/business"):
        tg("sendMessage", chat_id=chat, text=T[lang]["biz_help"], parse_mode="HTML")
        return
    if text.startswith("/advertise"):
        st = core.growth_stats()
        tg("sendMessage", chat_id=chat, parse_mode="HTML", text=T[lang]["advertise"].format(
            users=st.get("users", "—"), active30=st.get("active30", "—"), dl30=st.get("dl30", "—")))
        core.log("advertise_view", m["from"]["id"], lang=lang)
        if m["from"]["id"] != core.admin_id() and core.admin_id():
            u = m["from"]
            tg("sendMessage", chat_id=core.admin_id(), text=f"💼 Интерес к рекламе: {core.ucode(u['id'])} открыл /advertise")
        return
    if m["from"]["id"] == core.admin_id() and text.startswith(("/ad_set", "/ad_off", "/ad_stats")):
        return handle_ad_admin(chat, text)
    if text.startswith("/sources") and m["from"]["id"] == core.admin_id():
        src = core._rpc("linkster_start_sources", p_days=30) or {}
        tg("sendMessage", chat_id=chat, text=("📣 Новые /start по меткам за 30 дней:\n" + "\n".join(
            f"• {k[3:]}: {v}" for k, v in src.items())) if src else
            "Меток пока нет. Ссылка для посева: https://t.me/linkster_bot?start=ad_<канал>, например ad_shohona")
        return
    if text.startswith("/channel_check") and m["from"]["id"] == core.admin_id():
        me = (tg("getMe").get("result") or {}).get("id")
        r = tg("getChatMember", chat_id=core.CHANNEL, user_id=me)
        st = (r.get("result") or {})
        ok = st.get("status") == "administrator" and st.get("can_post_messages")
        tg("sendMessage", chat_id=chat, text=(f"✅ Бот — админ {core.CHANNEL} и может публиковать. Контент-план включён: "
                                              f"посты в 19:00 по Ташкенту." if ok else
                                              f"⚠️ Бот не может публиковать в {core.CHANNEL}: "
                                              f"{st.get('status') or r.get('description')}. Дай ему право «Публикация сообщений»."))
        return
    if text.startswith("/promo_preview") and m["from"]["id"] == core.admin_id():
        arg = text.split(maxsplit=1)[1].strip() if " " in text else ""
        import json as _j
        items = _j.loads((core.HERE / "promo.json").read_text())
        for it in items if arg in ("", "all") else [i for i in items if i["date"] == arg]:
            tg("sendMessage", chat_id=chat, text=f"🗓 <b>{it['date']}</b> · {it['topic']}\n\n{it['ru']}", parse_mode="HTML",
               disable_web_page_preview=True, reply_markup=core.promo_kb("ru", chat))
        return
    if text.startswith(("/menu", "/help")):
        t_, kb_ = core.menu_page("home", lang)
        return tg("sendMessage", chat_id=chat, text=t_, parse_mode="HTML", reply_markup=kb_)
    if text.startswith("/who") and m["from"]["id"] == core.admin_id():
        arg = text[4:].strip()
        uid = core.uid_by_code(arg) if arg else None
        if not uid:
            return tg("sendMessage", chat_id=chat, text="Формат: /who U-17" if not arg else f"{arg}: не нашёл такого пользователя.")
        r = core.lookup_users([uid])[0]
        return tg("sendMessage", chat_id=chat, text=f"{core.ucode(uid)}: {'@' + r['username'] if r['username'] else '(без юзернейма)'} — {r['name']}")
    if text.split()[0].split("@")[0] in ("/today", "/yesterday", "/tomorrow") and m["from"]["id"] == core.admin_id():
        # /tomorrow kept as an alias of /yesterday: that is what the owner asked for
        off, label = (0, "сегодня") if text.startswith("/today") else (-1, "вчера")
        rows = core.lookup_users(core.new_ids(off))
        lines = [f"{core.ucode(r['id'])} · {'@' + r['username'] if r['username'] else '(без юзернейма)'} — {r['name']}" for r in rows]
        return tg("sendMessage", chat_id=chat, text=(f"👥 Новые {label}: {len(rows)}\n" + "\n".join(lines)) if rows else f"Новых {label} нет.")
    if text.startswith("/sites"):
        return tg("sendMessage", chat_id=chat, text=T[lang]["sites"], parse_mode="HTML", disable_web_page_preview=True)
    if text.startswith("/group"):
        t_, kb_ = core.menu_page("group", lang)
        return tg("sendMessage", chat_id=chat, text=t_, parse_mode="HTML", reply_markup=kb_)
    if text.startswith("/start"):
        arg = text.split(maxsplit=1)[1] if " " in text else ""
        ref = core.ref_from(arg)
        ref = ref if ref and ref != m["from"]["id"] else None
        tg("sendMessage", chat_id=chat, text=T[lang]["start"], parse_mode="HTML",
           reply_markup={"inline_keyboard": [[{"text": T[lang]["m_back"].replace("◀️ ", "📋 "), "callback_data": "m:home"}]]})
        core.log("start", m["from"]["id"], lang=lang, source="bot", detail=(f"ref:{ref}" if ref else (arg[:40] or None)),
                 **core.who(m["from"]))
        return
    url, kind = clean_url(text)
    if not url and (core.kv_get(f"await_fb:{m['from']['id']}") or {}).get("v") == "1":
        core.kv_set(f"await_fb:{m['from']['id']}", "0")
        u = m["from"]
        core.log("feedback", u["id"], lang=lang, detail=text[:500])
        if core.admin_id():
            tg("sendMessage", chat_id=core.admin_id(), parse_mode="HTML", disable_web_page_preview=True,
               text=core.html_escape(f"💬 Отзыв от {core.ucode(u['id'])}:")
               + f"\n\n<pre>{core.html_escape(text[:3500])}</pre>")
        tg("sendMessage", chat_id=chat, text=T[lang]["fb_thanks"], reply_to_message_id=m["message_id"])
        return
    if not url:
        tg("sendMessage", chat_id=chat, text=T[lang][kind], reply_to_message_id=m["message_id"])
        return relay_to_admin(m, text, lang, kind)
    # format first (MP4 / MP3): only what was asked for is downloaded. Several links: one question per link.
    links = core.all_urls(text)
    for u_, k_ in links:
        lid = core.link_put(u_, lang) if len(links) > 1 else ""
        kb = {"inline_keyboard": [[{"text": T[lang]["mp4"], "callback_data": f"d:mp4:{lid}".rstrip(":")},
                                   {"text": T[lang]["mp3"], "callback_data": f"d:mp3:{lid}".rstrip(":")}]]}
        q = T[lang]["choose"] + (f"\n{u_}" if len(links) > 1 else "")
        tg("sendMessage", chat_id=chat, text=q, reply_to_message_id=m["message_id"], reply_markup=kb,
           disable_web_page_preview=True)


RELAY_PER_DAY = 10   # a spammer must not flood the admin chat


def relay_to_admin(m, text, lang, kind):
    """Anything a user writes that is not a link (questions, complaints, ideas, stickers, voice):
    the user only gets the usual "send a link" reply; the admin gets a copy to spot real cases."""
    u, admin = m.get("from") or {}, core.admin_id()
    adult = core.adult_host(text)
    if adult:   # 18+ site: counted by domain only, never forwarded to the owner, the full link is not stored
        core.log("adult", u.get("id"), lang=lang, source="bot", detail=adult)
        return
    core.log("message", u.get("id"), lang=lang, source="bot", detail=(text or f"[{msg_type(m)}]")[:500], **core.who(u))
    if not admin or u.get("id") == admin:
        return
    day = time.strftime("%Y%m%d")
    k = f"relay:{u.get('id')}:{day}"
    n = int((core.kv_get(k) or {}).get("v") or 0)
    if n >= RELAY_PER_DAY:
        return
    core.kv_set(k, str(n + 1))
    name, nick = core.ucode(u.get("id")), ""
    note = "" if n + 1 < RELAY_PER_DAY else f"\n(лимит {RELAY_PER_DAY} в день, дальше сегодня не пересылаю)"
    head = f"✉️ {name} ({lang}) написал(а) не ссылку{' — ' + kind if kind == 'bad_host' else ''}:{note}"
    if text and not any(m.get(t) for t in MEDIA_TYPES):
        # in <pre>: any link a stranger wrote stays plain text, so the owner can't open a phishing page by a tap
        tg("sendMessage", chat_id=admin, parse_mode="HTML", disable_web_page_preview=True,
           text=f"{core.html_escape(head)}\n\n<pre>{core.html_escape(text[:3500])}</pre>")
    else:
        tg("sendMessage", chat_id=admin, text=head)
        tg("copyMessage", chat_id=admin, from_chat_id=m["chat"]["id"], message_id=m["message_id"])


MEDIA_TYPES = ("photo", "video", "voice", "audio", "document", "sticker", "animation", "video_note", "contact",
               "location", "poll")


def msg_type(m):
    return next((t for t in MEDIA_TYPES if m.get(t)), "message")


class handler(BaseHTTPRequestHandler):
    def _ok(self, body=b"ok"):
        self.send_response(200); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)

    def do_GET(self):
        self._ok()

    def do_POST(self):
        import hmac
        if not hmac.compare_digest(self.headers.get("X-Telegram-Bot-Api-Secret-Token") or "", core.SECRET):
            self.send_response(403); self.end_headers(); return
        n = int(self.headers.get("Content-Length") or 0)
        try:
            handle(json.loads(self.rfile.read(n) or b"{}"))
        except Exception as e:
            print("webhook error", repr(e))
            core.log("crash", None, source="webhook", detail=f"webhook: {repr(e)[:400]}")
        self._ok()
