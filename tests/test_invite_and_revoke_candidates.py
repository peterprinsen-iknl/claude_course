"""Acceptance tests for docs/specs/004-invite-and-revoke-candidates.md."""

import re

import pytest

from conftest import link_in, path_of


def form_for(client, name="Jan de Vries", email="jan@example.com"):
    token = re.search(r'name="form_token" value="([^"]+)"', client.get("/invites/new").get_data(as_text=True)).group(1)
    return {"name": name, "email": email, "form_token": token}


@pytest.fixture
def invite(examiner_client, outbox):
    """Create an invite through the UI; returns (id, link path)."""

    def make(name="Jan de Vries", email="jan@example.com"):
        response = examiner_client.post("/invites/new", data=form_for(examiner_client, name, email))
        assert response.status_code == 302
        return path_of(link_in(outbox[-1]))

    return make


@pytest.fixture
def invite_id(query):
    return lambda email="jan@example.com": query("SELECT id FROM invite WHERE candidate_email = ?", email)[0][0]


def status_of(query, email="jan@example.com"):
    return query("SELECT status FROM invite WHERE candidate_email = ?", email)[0][0]


# SC-001 (FR-001, FR-002, FR-007)
def test_invite_sends_email_with_unique_link_and_appears_in_list(examiner_client, outbox, query):
    response = examiner_client.post("/invites/new", data=form_for(examiner_client))
    assert response.status_code == 302

    assert len(outbox) == 1
    message = outbox[0]
    assert message["To"] == "jan@example.com"
    assert "Jan de Vries" in message.get_content()
    assert link_in(message).startswith("http://exam.test/exam/")
    assert query("SELECT status FROM invite") == [("invited",)]

    page = examiner_client.get("/invites").get_data(as_text=True)
    assert "Jan de Vries" in page and "jan@example.com" in page and "invited" in page


# SC-002 (FR-002)
def test_links_are_unique_and_unguessable(invite):
    first = invite("A One", "a@example.com")
    second = invite("B Two", "b@example.com")
    assert first != second
    assert len(first.rsplit("/", 1)[1]) >= 43  # 256 bits, url-safe base64


# SC-003 (FR-005)
@pytest.mark.parametrize("name, email", [("", "jan@example.com"), ("   ", "jan@example.com"), ("Jan", "jan@"), ("Jan", "")])
def test_invalid_invite_is_rejected(examiner_client, outbox, query, name, email):
    response = examiner_client.post("/invites/new", data=form_for(examiner_client, name, email))
    assert response.status_code == 400
    assert outbox == [] and query("SELECT count(*) FROM invite") == [(0,)]


def test_invalid_fields_are_highlighted(examiner_client):
    page = examiner_client.post("/invites/new", data=form_for(examiner_client, "", "jan@")).get_data(as_text=True)
    assert "Enter the candidate&#39;s name." in page and "Enter a valid email address." in page


# SC-004 (FR-006) and EC-3
def test_second_active_invite_for_the_same_address_is_blocked(examiner_client, invite, outbox, query):
    invite()
    response = examiner_client.post("/invites/new", data=form_for(examiner_client, "Jan again", "  JAN@example.com "))
    assert response.status_code == 400
    assert "already has an active invite" in response.get_data(as_text=True)
    assert query("SELECT count(*) FROM invite") == [(1,)] and len(outbox) == 1


def test_address_can_be_invited_again_after_revoking(examiner_client, invite, invite_id):
    invite()
    examiner_client.post(f"/invites/{invite_id()}/revoke")
    assert examiner_client.post("/invites/new", data=form_for(examiner_client)).status_code == 302


# SC-005 (FR-003)
def test_link_of_a_submitted_exam_cannot_be_used_again(client, examiner_client, invite, query):
    link = invite()
    query("UPDATE invite SET status = 'submitted'")
    response = client.get(link)
    assert "already" in response.get_data(as_text=True).lower() or "submitted" in response.get_data(as_text=True).lower()


# SC-006 (FR-004)
def test_link_does_not_expire(client, examiner_client, invite, fake_clock):
    link = invite()
    fake_clock.advance(days=90)
    response = client.get(link)
    assert response.status_code == 200
    assert "Jan de Vries" in response.get_data(as_text=True)


# SC-007 (FR-008)
def test_resend_sends_the_same_link(examiner_client, invite, invite_id, outbox):
    link = invite()
    assert examiner_client.post(f"/invites/{invite_id()}/resend").status_code == 302
    assert len(outbox) == 2
    assert path_of(link_in(outbox[1])) == link


def test_resend_is_refused_for_revoked_invites(examiner_client, invite, invite_id, outbox):
    invite()
    examiner_client.post(f"/invites/{invite_id()}/revoke")
    examiner_client.post(f"/invites/{invite_id()}/resend")
    assert len(outbox) == 1


# SC-008 (FR-009, FR-010)
def test_revoking_before_the_candidate_starts(client, examiner_client, invite, invite_id, query):
    link = invite()
    confirm = examiner_client.get(f"/invites/{invite_id()}/revoke")
    assert "Jan de Vries" in confirm.get_data(as_text=True)

    assert examiner_client.post(f"/invites/{invite_id()}/revoke").status_code == 302
    assert status_of(query) == "revoked"
    response = client.get(link)
    assert response.status_code == 403
    assert "withdrawn" in response.get_data(as_text=True)


# SC-009 (FR-009)
def test_cancelling_the_confirmation_leaves_the_invite_active(examiner_client, invite, invite_id, query):
    invite()
    examiner_client.get(f"/invites/{invite_id()}/revoke")  # the confirmation page; cancel = do not post
    assert status_of(query) == "invited"


# SC-010 (FR-011): the status is revoked; answers are kept (see test_take_the_exam.py)
def test_revoking_a_started_invite(client, examiner_client, invite, invite_id, query):
    link = invite()
    query("UPDATE invite SET status = 'started'")
    examiner_client.post(f"/invites/{invite_id()}/revoke")
    assert status_of(query) == "revoked"
    assert client.get(link).status_code == 403


# SC-011 (FR-012)
def test_submitted_invite_cannot_be_revoked(examiner_client, invite, invite_id, query):
    invite()
    query("UPDATE invite SET status = 'submitted'")
    response = examiner_client.post(f"/invites/{invite_id()}/revoke")
    assert "no longer be revoked" in examiner_client.get(response.headers["Location"]).get_data(as_text=True)
    assert status_of(query) == "submitted"


# SC-012 (FR-013)
def test_candidates_and_anonymous_users_cannot_invite_or_revoke(app, invite, invite_id):
    invite()
    anonymous = app.test_client()
    assert anonymous.get("/invites").status_code == 302
    assert anonymous.post("/invites/new", data={"name": "x", "email": "x@example.com"}).status_code == 302
    assert anonymous.post(f"/invites/{invite_id()}/revoke").status_code == 302


# EC-1
def test_email_failure_keeps_the_invite_and_resend_works(app, examiner_client, query, outbox, invite_id):
    app.config["MAIL_FAIL"] = True
    response = examiner_client.post("/invites/new", data=form_for(examiner_client))
    assert "could not be sent" in examiner_client.get(response.headers["Location"]).get_data(as_text=True)
    assert status_of(query) == "invited"

    app.config["MAIL_FAIL"] = False
    examiner_client.post(f"/invites/{invite_id()}/resend")
    assert len(outbox) == 1


# EC-2, EC-7
def test_double_submit_sends_one_invite(examiner_client, query, outbox):
    data = form_for(examiner_client)
    examiner_client.post("/invites/new", data=data)
    examiner_client.post("/invites/new", data=data)
    assert query("SELECT count(*) FROM invite") == [(1,)] and len(outbox) == 1


def test_revoking_twice_is_a_success(examiner_client, invite, invite_id, query):
    invite()
    examiner_client.post(f"/invites/{invite_id()}/revoke")
    assert examiner_client.post(f"/invites/{invite_id()}/revoke").status_code == 302
    assert status_of(query) == "revoked"


# EC-5
@pytest.mark.parametrize("path", ["/exam/not-a-real-token", "/exam/" + "x" * 43, "/exam/%00"])
def test_unknown_links_get_a_generic_message(client, invite, path):
    invite()
    response = client.get(path)
    assert response.status_code == 404
    assert "not valid" in response.get_data(as_text=True)
    assert "jan" not in response.get_data(as_text=True).lower()


# NFR-005 / EC-3
def test_email_is_stored_normalized(examiner_client, query):
    examiner_client.post("/invites/new", data=form_for(examiner_client, "Jan", "  JAN@Example.COM "))
    assert query("SELECT candidate_email FROM invite") == [("jan@example.com",)]


def test_database_allows_one_active_invite_per_address(app, invite, query):
    invite()
    import sqlite3

    with pytest.raises(sqlite3.IntegrityError):
        query(
            """INSERT INTO invite (id, candidate_name, candidate_email, token, status, created_by, created_at)
               SELECT 'x', 'Dup', candidate_email, 'othertoken', 'invited', created_by, created_at FROM invite"""
        )


# SC-013 (FR-014)
def test_the_list_shows_the_emailed_link_and_it_opens_the_welcome_page(client, examiner_client, invite, invite_id, outbox, query):
    link = invite()
    page = examiner_client.get("/invites").get_data(as_text=True)
    assert f'value="http://exam.test{link}"' in page and f'href="http://exam.test{link}"' in page
    assert path_of(link_in(outbox[0])) == link  # the link in the list is the one in the email

    assert "Welcome, Jan de Vries" in client.get(link).get_data(as_text=True)
    assert query("SELECT status FROM invite") == [("invited",)]  # looking at the welcome page starts nothing

    examiner_client.post(f"/invites/{invite_id()}/revoke")
    assert link not in examiner_client.get("/invites").get_data(as_text=True)


def test_started_invites_show_their_link_but_submitted_ones_do_not(examiner_client, invite, query):
    link = invite("A One", "a@example.com")
    other = invite("B Two", "b@example.com")
    query("UPDATE invite SET status = 'started' WHERE candidate_email = 'a@example.com'")
    query("UPDATE invite SET status = 'submitted' WHERE candidate_email = 'b@example.com'")
    page = examiner_client.get("/invites").get_data(as_text=True)
    assert link in page and other not in page


def test_only_examiners_see_the_links(app, invite):
    link = invite()
    anonymous = app.test_client()
    response = anonymous.get("/invites")
    assert response.status_code == 302 and link not in response.get_data(as_text=True)
