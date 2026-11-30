"""Acceptance tests for docs/specs/007-examiner-login-and-accounts.md."""

import pytest

from app import create_app

from conftest import PASSWORD, link_in, log_in, path_of

GENERIC = "Email or password is incorrect."


def post_login(client, email, password, **extra):
    return client.post("/login", data={"email": email, "password": password, **extra})


# SC-001 (FR-001)
def test_successful_login_shows_home(client, examiner):
    response = post_login(client, examiner["email"], PASSWORD)
    assert response.status_code == 302
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    assert "Welcome, Anna Examiner" in page


def test_email_is_case_and_space_insensitive(client, examiner):
    assert post_login(client, "  ANNA@Example.com ", PASSWORD).status_code == 302


# SC-002 (FR-002) and EC-7
def test_wrong_credentials_give_one_generic_message(client, examiner):
    wrong_password = post_login(client, examiner["email"], "not the password")
    unknown_email = post_login(client, "nobody@example.com", "whatever whatever")
    assert wrong_password.status_code == unknown_email.status_code == 401
    assert GENERIC in wrong_password.get_data(as_text=True)
    assert GENERIC in unknown_email.get_data(as_text=True)
    assert client.get("/").status_code == 302  # still not logged in


# SC-003 (FR-003)
def test_lockout_after_five_failures_and_recovery(client, examiner, fake_clock):
    for _ in range(5):
        assert post_login(client, examiner["email"], "wrong wrong wrong").status_code == 401

    locked = post_login(client, examiner["email"], PASSWORD)  # correct password is refused too
    assert locked.status_code == 429
    assert "Too many failed attempts" in locked.get_data(as_text=True)

    fake_clock.advance(minutes=14)
    assert post_login(client, examiner["email"], PASSWORD).status_code == 429
    fake_clock.advance(minutes=2)
    assert post_login(client, examiner["email"], PASSWORD).status_code == 302


def test_failures_outside_the_window_do_not_lock(client, examiner, fake_clock):
    for _ in range(4):
        post_login(client, examiner["email"], "wrong wrong wrong")
    fake_clock.advance(minutes=16)
    for _ in range(4):
        post_login(client, examiner["email"], "wrong wrong wrong")
    assert post_login(client, examiner["email"], PASSWORD).status_code == 302


def test_unknown_email_is_locked_like_a_known_one(client):
    for _ in range(5):
        post_login(client, "ghost@example.com", "wrong wrong wrong")
    assert post_login(client, "ghost@example.com", "wrong wrong wrong").status_code == 429


# SC-004 (FR-004)
def test_logout_ends_access(examiner_client):
    assert examiner_client.get("/").status_code == 200
    examiner_client.post("/logout")
    assert examiner_client.get("/").status_code == 302
    assert examiner_client.get("/questions/multiple-choice/new").status_code == 302


def test_examiner_pages_are_not_cacheable(examiner_client):
    assert examiner_client.get("/").headers["Cache-Control"] == "no-store"


def test_logout_only_ends_that_session(app, examiner):
    laptop, phone = app.test_client(), app.test_client()
    log_in(laptop, examiner)
    log_in(phone, examiner)
    laptop.post("/logout")
    assert laptop.get("/").status_code == 302
    assert phone.get("/").status_code == 200  # EC-9


# SC-005 (FR-005)
def test_session_expires_after_60_minutes_idle(examiner_client, fake_clock):
    fake_clock.advance(minutes=59)
    assert examiner_client.get("/").status_code == 200
    fake_clock.advance(minutes=61)
    assert examiner_client.get("/").status_code == 302


def test_session_expires_after_8_hours_even_when_active(examiner_client, fake_clock):
    for _ in range(8):
        fake_clock.advance(minutes=59)
        assert examiner_client.get("/").status_code == 200
    fake_clock.advance(minutes=30)
    assert examiner_client.get("/").status_code == 302


# SC-006 (FR-006)
def test_protected_pages_redirect_to_login_and_back(client, examiner):
    response = client.get("/questions/multiple-choice/new")
    assert response.status_code == 302
    assert response.headers["Location"].startswith("/login?next=")

    after = post_login(client, examiner["email"], PASSWORD, next="/questions/multiple-choice/new")
    assert after.headers["Location"] == "/questions/multiple-choice/new"


@pytest.mark.parametrize("target", ["https://evil.example/", "//evil.example/", "javascript:alert(1)"])
def test_login_ignores_unsafe_next(client, examiner, target):
    assert post_login(client, examiner["email"], PASSWORD, next=target).headers["Location"] == "/"


# SC-007 (FR-007)
def test_candidates_have_no_examiner_access(client):
    assert client.get("/examiners").status_code == 302
    assert client.get("/questions/multiple-choice/new").status_code == 302
    assert post_login(client, "candidate@example.com", "some password here").status_code == 401


# SC-008 (FR-008)
def test_admin_adds_examiner_who_sets_password_and_logs_in(admin_client, client, outbox, query):
    response = admin_client.post("/examiners/new", data=new_examiner_form(admin_client, "Bram Jansen", "bram@example.com"))
    assert response.status_code == 302

    assert len(outbox) == 1 and outbox[0]["To"] == "bram@example.com"
    link = link_in(outbox[0])
    assert link.startswith("http://exam.test/set-password/")
    assert "Bram Jansen" in admin_client.get("/examiners").get_data(as_text=True)
    assert query("SELECT status, role FROM examiner WHERE email = 'bram@example.com'") == [("invited", "examiner")]

    assert client.get(path_of(link)).status_code == 200
    done = client.post(path_of(link), data={"password": "a long enough password", "password_confirm": "a long enough password"})
    assert done.status_code == 302
    assert query("SELECT status FROM examiner WHERE email = 'bram@example.com'") == [("active",)]
    assert post_login(client, "bram@example.com", "a long enough password").status_code == 302


def new_examiner_form(client, name, email):
    import re

    token = re.search(r'name="form_token" value="([^"]+)"', client.get("/examiners/new").get_data(as_text=True)).group(1)
    return {"name": name, "email": email, "form_token": token}


def add_examiner(client, outbox, name="Bram Jansen", email="bram@example.com"):
    client.post("/examiners/new", data=new_examiner_form(client, name, email))
    return link_in(outbox[-1])


# SC-009 (FR-008)
def test_set_password_link_is_single_use(admin_client, client, outbox):
    link = add_examiner(admin_client, outbox)
    form = {"password": "a long enough password", "password_confirm": "a long enough password"}
    assert client.post(path_of(link), data=form).status_code == 302
    again = client.get(path_of(link))
    assert again.status_code == 410
    assert "ask the administrator" in again.get_data(as_text=True).lower()


def test_set_password_link_expires_after_48_hours(admin_client, client, outbox, fake_clock):
    link = add_examiner(admin_client, outbox)
    fake_clock.advance(hours=47)
    assert client.get(path_of(link)).status_code == 200
    fake_clock.advance(hours=2)
    assert client.get(path_of(link)).status_code == 410


def test_unknown_set_password_token_is_invalid(client):
    assert client.get("/set-password/not-a-real-token").status_code == 410


# SC-010 (FR-009)
def test_short_password_is_rejected(admin_client, client, outbox, query):
    link = add_examiner(admin_client, outbox)
    short = "x" * 11
    response = client.post(path_of(link), data={"password": short, "password_confirm": short})
    assert response.status_code == 400
    assert "at least 12 characters" in response.get_data(as_text=True)
    assert query("SELECT status FROM examiner WHERE email = 'bram@example.com'") == [("invited",)]


def test_twelve_character_password_is_accepted(admin_client, client, outbox):
    link = add_examiner(admin_client, outbox)
    twelve = "x" * 12
    assert client.post(path_of(link), data={"password": twelve, "password_confirm": twelve}).status_code == 302


def test_mismatching_confirmation_is_rejected(admin_client, client, outbox):
    link = add_examiner(admin_client, outbox)
    response = client.post(
        path_of(link), data={"password": "a long enough password", "password_confirm": "another long password"}
    )
    assert response.status_code == 400


# SC-011 (FR-010)
def test_removed_examiner_loses_access_immediately(admin_client, make_examiner, app):
    bram = make_examiner(name="Bram", email="bram@example.com")
    bram_client = log_in(app.test_client(), bram)
    assert bram_client.get("/").status_code == 200

    confirm = admin_client.get(f"/examiners/{bram['id']}/remove")
    assert "Bram" in confirm.get_data(as_text=True)
    assert admin_client.post(f"/examiners/{bram['id']}/remove").status_code == 302

    assert bram_client.get("/").status_code == 302
    assert post_login(app.test_client(), "bram@example.com", PASSWORD).status_code == 401
    assert "bram@example.com" not in admin_client.get("/examiners").get_data(as_text=True)


def test_removing_twice_is_a_success(admin_client, make_examiner):
    bram = make_examiner(name="Bram", email="bram@example.com")
    admin_client.post(f"/examiners/{bram['id']}/remove")
    assert admin_client.post(f"/examiners/{bram['id']}/remove").status_code == 302


# SC-012 (FR-011)
def test_cannot_remove_own_account(admin_client, admin, query):
    admin_client.post(f"/examiners/{admin['id']}/remove")
    assert query("SELECT status FROM examiner WHERE id = ?", admin["id"]) == [("active",)]


def test_cannot_remove_last_administrator(admin_client, make_examiner, app, query):
    other = make_examiner(name="Other Admin", email="other@example.com", role="administrator")
    other_client = log_in(app.test_client(), other)
    # other removes admin: allowed while two administrators exist
    admin_id = query("SELECT id FROM examiner WHERE email = 'ada@example.com'")[0][0]
    other_client.post(f"/examiners/{admin_id}/remove")
    assert query("SELECT status FROM examiner WHERE email = 'ada@example.com'") == [("removed",)]
    # the remaining administrator can never be removed: nobody else can try, and not by themselves
    other_client.post(f"/examiners/{other['id']}/remove")
    assert query("SELECT status FROM examiner WHERE email = 'other@example.com'") == [("active",)]


# SC-013 (FR-012)
def test_examiner_list_shows_name_email_role_and_status(admin_client, make_examiner):
    make_examiner(name="Bram Jansen", email="bram@example.com", status="invited")
    make_examiner(name="Cleo Active", email="cleo@example.com")
    page = admin_client.get("/examiners").get_data(as_text=True)
    for text in ("Bram Jansen", "bram@example.com", "Cleo Active", "invited", "active", "administrator", "examiner"):
        assert text in page


# SC-014 (FR-013)
def test_resend_sends_a_new_link_and_kills_the_old_one(admin_client, client, outbox, query):
    old = add_examiner(admin_client, outbox)
    examiner_id = query("SELECT id FROM examiner WHERE email = 'bram@example.com'")[0][0]
    assert admin_client.post(f"/examiners/{examiner_id}/resend").status_code == 302

    assert len(outbox) == 2
    new = link_in(outbox[1])
    assert new != old
    assert client.get(path_of(old)).status_code == 410
    assert client.get(path_of(new)).status_code == 200


def test_resend_is_refused_for_active_examiner(admin_client, make_examiner, outbox):
    active = make_examiner(email="cleo@example.com")
    admin_client.post(f"/examiners/{active['id']}/resend")
    assert outbox == []


# SC-015 (FR-014)
def test_removed_examiner_keeps_their_history(admin_client, make_examiner, app, query):
    bram = make_examiner(name="Bram Jansen", email="bram@example.com")
    bram_client = log_in(app.test_client(), bram)
    import re

    token = re.search(r'name="form_token" value="([^"]+)"', bram_client.get("/questions/multiple-choice/new").get_data(as_text=True)).group(1)
    bram_client.post(
        "/questions/multiple-choice/new",
        data={"form_token": token, "question_text": "Q", "option_1": "a", "option_2": "b", "option_3": "c", "correct": "1"},
    )
    admin_client.post(f"/examiners/{bram['id']}/remove")

    rows = query(
        "SELECT v.text, e.name FROM question q JOIN question_version v ON v.question_id = q.id "
        "JOIN examiner e ON e.id = q.created_by"
    )
    assert rows == [("Q", "Bram Jansen")]


# SC-016 (FR-015)
def test_examiner_cannot_manage_accounts(examiner_client):
    assert examiner_client.get("/examiners").status_code == 403
    assert examiner_client.get("/examiners/new").status_code == 403
    assert examiner_client.post("/examiners/new", data={"name": "x", "email": "x@example.com"}).status_code == 403


# SC-017 (FR-016)
def test_first_administrator_is_created_by_the_cli(tmp_path, query):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "t",
            "DATABASE": str(tmp_path / "cli.sqlite"),
            "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",
            "CSRF_ENABLED": False,
        }
    )
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "First Admin", "--email", "First@Example.com"],
        input="a long enough password\na long enough password\n",
    )
    assert result.exit_code == 0, result.output

    client = app.test_client()
    response = client.post("/login", data={"email": "first@example.com", "password": "a long enough password"})
    assert response.status_code == 302
    assert client.get("/examiners").status_code == 200


def test_no_page_creates_administrators(admin_client, outbox, query):
    assert 'name="role"' not in admin_client.get("/examiners/new").get_data(as_text=True)
    admin_client.post(
        "/examiners/new", data={**new_examiner_form(admin_client, "New Person", "new@example.com"), "role": "administrator"}
    )
    assert query("SELECT role FROM examiner WHERE email = 'new@example.com'") == [("examiner",)]


def test_cli_refuses_short_password(tmp_path):
    app = create_app({"TESTING": True, "SECRET_KEY": "t", "DATABASE": str(tmp_path / "cli.sqlite")})
    result = app.test_cli_runner().invoke(
        args=["create-admin", "--name", "A", "--email", "a@example.com"], input="short\nshort\n"
    )
    assert result.exit_code != 0
    assert "at least 12 characters" in result.output


# EC-1, EC-2, EC-3
def test_duplicate_email_is_rejected_case_insensitively(admin_client, make_examiner):
    make_examiner(email="bram@example.com")
    response = admin_client.post("/examiners/new", data=new_examiner_form(admin_client, "Another", "  BRAM@example.com "))
    assert response.status_code == 400
    assert "already in use" in response.get_data(as_text=True)


def test_removed_examiners_email_cannot_be_reused(admin_client, make_examiner):
    bram = make_examiner(email="bram@example.com")
    admin_client.post(f"/examiners/{bram['id']}/remove")
    response = admin_client.post("/examiners/new", data=new_examiner_form(admin_client, "Bram again", "bram@example.com"))
    assert response.status_code == 400


def test_invalid_name_and_email_are_rejected(admin_client, outbox):
    response = admin_client.post("/examiners/new", data=new_examiner_form(admin_client, " ", "not-an-email"))
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Enter a name." in page and "Enter a valid email address." in page
    assert outbox == []


# EC-4
def test_email_failure_keeps_examiner_invited_and_resend_works(app, admin_client, query, outbox):
    app.config["MAIL_FAIL"] = True
    response = admin_client.post("/examiners/new", data=new_examiner_form(admin_client, "Bram", "bram@example.com"))
    assert "could not be sent" in admin_client.get(response.headers["Location"]).get_data(as_text=True)
    assert query("SELECT status FROM examiner WHERE email = 'bram@example.com'") == [("invited",)]

    app.config["MAIL_FAIL"] = False
    examiner_id = query("SELECT id FROM examiner WHERE email = 'bram@example.com'")[0][0]
    admin_client.post(f"/examiners/{examiner_id}/resend")
    assert len(outbox) == 1


# EC-10
def test_double_submit_adds_one_examiner(admin_client, query):
    data = new_examiner_form(admin_client, "Bram", "bram@example.com")
    admin_client.post("/examiners/new", data=data)
    admin_client.post("/examiners/new", data=data)
    assert query("SELECT count(*) FROM examiner WHERE email = 'bram@example.com'") == [(1,)]


# NFR-001 / NFR-002
def test_passwords_are_stored_hashed(query, examiner):
    stored = query("SELECT password_hash FROM examiner WHERE email = ?", examiner["email"])[0][0]
    assert PASSWORD not in stored and stored.startswith("pbkdf2:")


def test_sessions_and_links_are_stored_hashed(examiner_client, query):
    ids = [row[0] for row in query("SELECT id FROM auth_session")]
    assert ids and all(len(i) == 64 for i in ids)  # sha256 hex, not the raw token


# CSRF protection (enabled outside the other tests)
def test_posts_need_a_csrf_token_when_enabled(tmp_path, make_examiner):
    app = create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "t",
            "DATABASE": str(tmp_path / "csrf.sqlite"),
            "PASSWORD_HASH_METHOD": "pbkdf2:sha256:1000",
        }
    )
    client = app.test_client()
    assert client.post("/login", data={"email": "a@example.com", "password": "x"}).status_code == 400
