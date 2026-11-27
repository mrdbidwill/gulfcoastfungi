from allauth.account.adapter import DefaultAccountAdapter


class ClosedSignupAdapter(DefaultAccountAdapter):
    """Registration is closed: accounts are created by an Admin (BUILD_SPEC §3)."""

    def is_open_for_signup(self, request):
        return False
