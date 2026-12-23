"""The two accounts shown on the login page when DEMO_LOGIN is on."""

DEMO_ACCOUNTS = [
    {
        'username': 'demo_admin', 'password': 'godown-admin-1', 'is_staff': True,
        'title': 'Admin', 'can': 'Can do everything, including salaries and deleting',
    },
    {
        'username': 'demo_staff', 'password': 'godown-staff-1', 'is_staff': False,
        'title': 'Staff', 'can': 'Can buy and sell, but cannot see salaries or delete',
    },
]
