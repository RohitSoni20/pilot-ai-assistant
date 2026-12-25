from types import SimpleNamespace

from app.services.vector_store import LocalSearchStore


def test_local_retrieval_isolated_by_account_and_approved_users(tmp_path):
    store = LocalSearchStore(tmp_path)
    store.index_fact(SimpleNamespace(
        id="owner-acme", tenant_id="tenant", user_id="owner", account_id="acme",
        conversation_id="thread-1", text="renewal date is March 23",
    ))
    store.index_fact(SimpleNamespace(
        id="other-account", tenant_id="tenant", user_id="owner", account_id="contoso",
        conversation_id="thread-2", text="renewal date is March 23",
    ))
    store.index_fact(SimpleNamespace(
        id="other-user", tenant_id="tenant", user_id="private-user", account_id="acme",
        conversation_id="thread-3", text="renewal date is March 23",
    ))
    results = store.search(
        tenant_id="tenant", user_id="collaborator", user_ids=["collaborator", "owner"],
        account_id="acme", conversation_id="thread-1", query="renewal date March 23",
    )
    assert results
    assert {fact_id for fact_id, _ in results} == {"owner-acme"}
