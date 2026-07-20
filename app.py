import time
from datetime import datetime
from abc import ABC, abstractmethod

import streamlit as st

# ============================================================
#  DOMAIN LOGIC (converted from the original console program)
# ============================================================

def get_current_timestamp():
    return time.ctime(time.time()).strip()


class AuctionException(Exception):
    def __init__(self, message):
        self.message = message
        super().__init__(self.message)

    def what(self):
        return self.message


class InsufficientBalanceException(AuctionException):
    def __init__(self):
        super().__init__("Insufficient balance!")


class InvalidBidException(AuctionException):
    def __init__(self):
        super().__init__("Bid must be higher than current highest bid!")


class Bid:
    def __init__(self, buyer_id, amount):
        self._buyer_id = buyer_id
        self._amount = amount
        self._timestamp = get_current_timestamp()

    def get_buyer_id(self):
        return self._buyer_id

    def get_amount(self):
        return self._amount

    def get_timestamp(self):
        return self._timestamp

    def __gt__(self, other):
        return self._amount > other._amount


class Item:
    next_id = 0

    def __init__(self, name, description, starting_price, category):
        Item.next_id += 1
        self._item_id = Item.next_id
        self._name = name
        self._description = description
        self._starting_price = starting_price
        self._category = category

    def get_id(self):
        return self._item_id

    def get_name(self):
        return self._name

    def get_description(self):
        return self._description

    def get_starting_price(self):
        return self._starting_price

    def get_category(self):
        return self._category


class UserBase(ABC):
    next_id = 0

    def __init__(self, username, password, email, initial_balance=0.0):
        UserBase.next_id += 1
        self._user_id = UserBase.next_id
        self._username = username
        self._password = password
        self._email = email
        self._balance = float(initial_balance)

    def get_id(self):
        return self._user_id

    def get_username(self):
        return self._username

    def get_email(self):
        return self._email

    def get_balance(self):
        return self._balance

    def authenticate(self, password):
        return self._password == password

    def add_balance(self, amount):
        self._balance += amount

    def deduct_balance(self, amount):
        if self._balance >= amount:
            self._balance -= amount
            return True
        return False

    @abstractmethod
    def get_user_type(self):
        pass


class Seller(UserBase):
    def __init__(self, username, password, email, balance=0.0):
        super().__init__(username, password, email, balance)
        self._posted_items = []

    def get_user_type(self):
        return "Seller"

    def add_posted_item(self, item_id):
        self._posted_items.append(item_id)

    def get_posted_items(self):
        return self._posted_items


class Buyer(UserBase):
    def __init__(self, username, password, email, balance=1000.0):
        super().__init__(username, password, email, balance)
        self._won_items = []
        self._bidding_items = []

    def get_user_type(self):
        return "Buyer"

    def add_won_item(self, item_id):
        self._won_items.append(item_id)

    def add_bidding_item(self, item_id):
        if item_id not in self._bidding_items:
            self._bidding_items.append(item_id)

    def remove_bidding_item(self, item_id):
        if item_id in self._bidding_items:
            self._bidding_items.remove(item_id)

    def get_won_items(self):
        return self._won_items

    def get_bidding_items(self):
        return self._bidding_items


class Auction:
    next_id = 0

    def __init__(self, item, seller, duration_hours, buy_now_price=0.0):
        Auction.next_id += 1
        self._auction_id = Auction.next_id
        self._item = item
        self._seller = seller
        self._bids = []
        self._end_time = time.time() + (duration_hours * 3600)
        self._is_active = True
        self._buy_now_price = buy_now_price

    def get_id(self):
        return self._auction_id

    def get_item(self):
        return self._item

    def get_seller(self):
        return self._seller

    def get_is_active(self):
        return self._is_active

    def get_buy_now_price(self):
        return self._buy_now_price

    def has_buy_now_option(self):
        return self._buy_now_price > 0

    def get_current_highest_bid(self):
        if not self._bids:
            return self._item.get_starting_price()
        return max(self._bids, key=lambda b: b.get_amount()).get_amount()

    def get_current_highest_bidder(self):
        if not self._bids:
            return -1
        return max(self._bids, key=lambda b: b.get_amount()).get_buyer_id()

    def get_bids(self):
        return sorted(self._bids, key=lambda b: b.get_amount(), reverse=True)

    def place_bid(self, buyer_id, amount):
        if not self._is_active:
            raise AuctionException("Auction has ended!")
        if amount <= self.get_current_highest_bid():
            raise InvalidBidException()
        self._bids.append(Bid(buyer_id, amount))
        return True

    def buy_now(self, buyer_id):
        if not self.has_buy_now_option():
            raise AuctionException("Buy Now not available for this auction!")
        if not self._is_active:
            raise AuctionException("Auction has ended!")
        self._bids.clear()
        self._bids.append(Bid(buyer_id, self._buy_now_price))
        self._is_active = False
        return True

    def check_and_declare_winner(self):
        if not self._is_active:
            return False
        if time.time() >= self._end_time:
            self._is_active = False
            return True
        return False

    def get_winning_bid(self):
        if self._is_active or not self._bids:
            return None
        return max(self._bids, key=lambda b: b.get_amount())

    def get_end_time(self):
        return self._end_time

    def force_end_now(self):
        # dev helper: move end time into the past so it can be processed
        self._end_time = time.time() - 1

    @staticmethod
    def get_next_id():
        return Auction.next_id


class AuctionHouseManager:
    def __init__(self):
        self.users = {}
        self.auctions = {}
        self.items = {}
        self.transaction_history = {}

    # ---------------- accounts ----------------
    def register_user(self, username, password, email, user_type, initial_balance=0.0):
        for user in self.users.values():
            if user.get_username() == username:
                return False, "Username already exists!"

        if user_type == "Seller":
            new_user = Seller(username, password, email, initial_balance)
        elif user_type == "Buyer":
            new_user = Buyer(username, password, email, initial_balance)
        else:
            return False, "Invalid user type!"

        self.users[new_user.get_id()] = new_user
        return True, f"Registration successful! Your ID is: {new_user.get_id()}"

    def login(self, username, password):
        for user in self.users.values():
            if user.get_username() == username and user.authenticate(password):
                return user
        return None

    # ---------------- auctions ----------------
    def post_auction(self, seller, name, description, category, starting_price,
                      duration_hours, buy_now_price):
        if starting_price <= 0 or duration_hours <= 0:
            return False, "Invalid price or duration!", None

        item = Item(name, description, starting_price, category)
        self.items[item.get_id()] = item

        auction = Auction(item, seller, duration_hours, buy_now_price)
        self.auctions[auction.get_id()] = auction
        seller.add_posted_item(item.get_id())

        return True, f"Auction posted successfully! Auction ID: {auction.get_id()}", auction

    def get_active_auctions(self):
        return [a for a in self.auctions.values() if a.get_is_active()]

    def search_auctions(self, mode, query):
        results = []
        for auction in self.auctions.values():
            if not auction.get_is_active():
                continue
            item = auction.get_item()
            if mode == "Category":
                if item.get_category().strip().lower() == query.strip().lower():
                    results.append(auction)
            else:
                q = query.strip().lower()
                if q in item.get_name().lower() or q in item.get_description().lower():
                    results.append(auction)
        return results

    def place_bid(self, buyer, auction_id, bid_amount):
        if auction_id not in self.auctions or not self.auctions[auction_id].get_is_active():
            return False, "Invalid auction ID or auction has ended!"

        auction = self.auctions[auction_id]

        if bid_amount > buyer.get_balance():
            return False, InsufficientBalanceException().what()

        try:
            auction.place_bid(buyer.get_id(), bid_amount)
            buyer.add_bidding_item(auction.get_item().get_id())
            return True, "Bid placed successfully!"
        except AuctionException as e:
            return False, e.what()

    def buy_now(self, buyer, auction_id):
        if auction_id not in self.auctions or not self.auctions[auction_id].get_is_active():
            return False, "Invalid auction ID or auction has ended!"

        auction = self.auctions[auction_id]
        price = auction.get_buy_now_price()

        if price > buyer.get_balance():
            return False, InsufficientBalanceException().what()

        try:
            if buyer.deduct_balance(price):
                auction.buy_now(buyer.get_id())
                buyer.add_won_item(auction.get_item().get_id())
                self.transaction_history.setdefault(buyer.get_id(), []).append(
                    (auction_id, price)
                )
                return True, "Congratulations! You purchased the item using Buy-Now!"
            return False, InsufficientBalanceException().what()
        except AuctionException as e:
            return False, e.what()

    def my_auctions(self, seller):
        return [a for a in self.auctions.values() if a.get_seller().get_id() == seller.get_id()]

    def won_items(self, buyer):
        return [self.items[i] for i in buyer.get_won_items() if i in self.items]

    def process_ended_auctions(self):
        messages = []
        for auction in self.auctions.values():
            if auction.check_and_declare_winner():
                winning_bid = auction.get_winning_bid()
                if winning_bid:
                    winner_id = winning_bid.get_buyer_id()
                    amount = winning_bid.get_amount()
                    if winner_id in self.users:
                        winner = self.users[winner_id]
                        if winner.deduct_balance(amount):
                            winner.add_won_item(auction.get_item().get_id())
                            winner.remove_bidding_item(auction.get_item().get_id())
                            self.transaction_history.setdefault(winner_id, []).append(
                                (auction.get_id(), amount)
                            )
                            messages.append(
                                f"Auction #{auction.get_id()} ended! Winner: "
                                f"{winner.get_username()} with bid ${amount:.2f}"
                            )
                        else:
                            messages.append(
                                f"Auction #{auction.get_id()} ended, but winner had "
                                f"insufficient balance to complete the purchase."
                            )
                else:
                    messages.append(f"Auction #{auction.get_id()} ended with no bids.")
        return messages

    def transaction_history_for(self, user):
        return self.transaction_history.get(user.get_id(), [])

    def leaderboard(self, top_n=10):
        total_spent = {}
        for user_id, trans_list in self.transaction_history.items():
            total_spent[user_id] = sum(t[1] for t in trans_list)
        ranked = sorted(total_spent.items(), key=lambda x: x[1], reverse=True)
        rows = []
        for user_id, amount in ranked[:top_n]:
            if user_id in self.users:
                rows.append((self.users[user_id].get_username(), amount))
        return rows


# ============================================================
#  STREAMLIT APP
# ============================================================

st.set_page_config(page_title="Auction House", page_icon="🔨", layout="wide")

CATEGORIES = ["Electronics", "Clothing", "Books", "Home", "Other"]


@st.cache_resource
def get_manager():
    return AuctionHouseManager()


manager = get_manager()

if "user_id" not in st.session_state:
    st.session_state.user_id = None
if "just_ended" not in st.session_state:
    st.session_state.just_ended = []

# Silently close out any auctions whose time has run out on every page load.
ended_now = manager.process_ended_auctions()
if ended_now:
    st.session_state.just_ended.extend(ended_now)


def current_user():
    uid = st.session_state.user_id
    if uid is not None and uid in manager.users:
        return manager.users[uid]
    return None


def time_remaining_str(auction):
    remaining = auction.get_end_time() - time.time()
    if remaining <= 0:
        return "CLOSED"
    hours = int(remaining // 3600)
    minutes = int((remaining % 3600) // 60)
    return f"{hours}h {minutes}m remaining"


def render_auction_card(auction, user, allow_bid=True):
    item = auction.get_item()
    with st.container(border=True):
        top_l, top_r = st.columns([3, 1])
        with top_l:
            st.markdown(f"**#{auction.get_id()} · {item.get_name()}**  \n"
                        f"_{item.get_category()}_")
            st.caption(item.get_description())
        with top_r:
            st.metric("Highest bid", f"${auction.get_current_highest_bid():.2f}")

        info_cols = st.columns(4)
        info_cols[0].write(f"**Seller:** {auction.get_seller().get_username()}")
        leader = auction.get_current_highest_bidder()
        info_cols[1].write(f"**Leading bidder:** {leader if leader != -1 else '—'}")
        info_cols[2].write(f"**Total bids:** {len(auction.get_bids())}")
        info_cols[3].write(f"**{time_remaining_str(auction)}**")

        if auction.has_buy_now_option():
            st.caption(f"💰 Buy-Now price: ${auction.get_buy_now_price():.2f}")

        with st.expander("Bid history"):
            bids = auction.get_bids()
            if not bids:
                st.write("No bids placed yet.")
            else:
                for b in bids:
                    st.write(
                        f"Buyer ID {b.get_buyer_id()} · ${b.get_amount():.2f} · {b.get_timestamp()}"
                    )

        if allow_bid and user and user.get_user_type() == "Buyer" and auction.get_seller().get_id() != user.get_id():
            bid_col, buy_col = st.columns([2, 1])
            with bid_col:
                with st.form(key=f"bid_form_{auction.get_id()}"):
                    amount = st.number_input(
                        "Your bid ($)",
                        min_value=0.0,
                        value=float(auction.get_current_highest_bid()) + 1.0,
                        step=1.0,
                        key=f"amount_{auction.get_id()}",
                    )
                    submitted = st.form_submit_button("Place bid")
                    if submitted:
                        ok, msg = manager.place_bid(user, auction.get_id(), amount)
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
            if auction.has_buy_now_option():
                with buy_col:
                    st.write("")
                    st.write("")
                    if st.button(f"Buy Now (${auction.get_buy_now_price():.2f})",
                                 key=f"buynow_{auction.get_id()}"):
                        ok, msg = manager.buy_now(user, auction.get_id())
                        if ok:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)
        elif allow_bid and user and auction.get_seller().get_id() == user.get_id():
            st.info("This is your own listing.")


# ---------------- Sidebar: auth ----------------
with st.sidebar:
    st.title("🔨 Auction House")
    user = current_user()

    if user is None:
        tab_login, tab_register = st.tabs(["Log in", "Register"])

        with tab_login:
            with st.form("login_form"):
                u = st.text_input("Username")
                p = st.text_input("Password", type="password")
                if st.form_submit_button("Log in"):
                    found = manager.login(u, p)
                    if found:
                        st.session_state.user_id = found.get_id()
                        st.rerun()
                    else:
                        st.error("Invalid username or password!")

        with tab_register:
            with st.form("register_form"):
                r_username = st.text_input("Username", key="r_username")
                r_password = st.text_input("Password", type="password", key="r_password")
                r_email = st.text_input("Email", key="r_email")
                r_type = st.radio("Account type", ["Buyer", "Seller"], horizontal=True)
                st.caption("Buyers start with $1000.00. Sellers start with $0.00.")
                if st.form_submit_button("Register"):
                    if not r_username or not r_password:
                        st.error("Username and password are required!")
                    else:
                        default_balance = 1000.0 if r_type == "Buyer" else 0.0
                        ok, msg = manager.register_user(
                            r_username, r_password, r_email, r_type, default_balance
                        )
                        if ok:
                            st.success(msg)
                        else:
                            st.error(msg)
    else:
        st.success(f"Logged in as **{user.get_username()}** ({user.get_user_type()})")
        st.metric("Balance", f"${user.get_balance():.2f}")

        with st.form("add_funds_form"):
            amount = st.number_input("Add funds ($)", min_value=0.0, step=10.0)
            if st.form_submit_button("Add funds"):
                if amount > 0:
                    user.add_balance(amount)
                    st.success(f"${amount:.2f} added! New balance: ${user.get_balance():.2f}")
                    st.rerun()
                else:
                    st.error("Invalid amount!")

        if st.button("Log out"):
            st.session_state.user_id = None
            st.rerun()

    if st.session_state.just_ended:
        st.divider()
        st.caption("Recent auction results")
        for m in st.session_state.just_ended[-5:]:
            st.caption(f"• {m}")

# ---------------- Main content ----------------
user = current_user()

tab_names = ["🏷️ Browse", "🔍 Search", "🏆 Leaderboard"]
if user and user.get_user_type() == "Seller":
    tab_names += ["📦 Post an item", "📋 My auctions"]
if user and user.get_user_type() == "Buyer":
    tab_names += ["🎉 Won items"]
if user:
    tab_names += ["💳 Transaction history"]

tabs = st.tabs(tab_names)
tab_map = dict(zip(tab_names, tabs))

with tab_map["🏷️ Browse"]:
    st.subheader("Active auctions")
    active = manager.get_active_auctions()
    if not active:
        st.info("No active auctions at the moment.")
    else:
        for auction in sorted(active, key=lambda a: a.get_id()):
            render_auction_card(auction, user)

with tab_map["🔍 Search"]:
    st.subheader("Search auctions")
    mode = st.radio("Search by", ["Category", "Keyword"], horizontal=True)
    if mode == "Category":
        query = st.selectbox("Category", CATEGORIES)
    else:
        query = st.text_input("Keyword (matches item name or description)")

    if st.button("Search") or query:
        results = manager.search_auctions(mode, query) if query else []
        if not results:
            st.info("No auctions found matching your search.")
        else:
            for auction in sorted(results, key=lambda a: a.get_id()):
                render_auction_card(auction, user)

with tab_map["🏆 Leaderboard"]:
    st.subheader("Top bidders")
    rows = manager.leaderboard()
    if not rows:
        st.info("No bidding activity yet.")
    else:
        st.table(
            {
                "Rank": list(range(1, len(rows) + 1)),
                "Username": [r[0] for r in rows],
                "Total spent": [f"${r[1]:.2f}" for r in rows],
            }
        )

if "📦 Post an item" in tab_map:
    with tab_map["📦 Post an item"]:
        st.subheader("Post a new auction")
        with st.form("post_auction_form"):
            name = st.text_input("Item name")
            description = st.text_area("Description")
            category = st.selectbox("Category", CATEGORIES)
            starting_price = st.number_input("Starting price ($)", min_value=0.0, step=1.0)
            duration_hours = st.number_input("Duration (hours)", min_value=1, step=1, value=24)
            buy_now_price = st.number_input(
                "Buy-Now price ($, 0 for none)", min_value=0.0, step=1.0
            )
            if st.form_submit_button("Post auction"):
                if not name:
                    st.error("Item name is required!")
                else:
                    ok, msg, _ = manager.post_auction(
                        user, name, description, category, starting_price,
                        duration_hours, buy_now_price,
                    )
                    if ok:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

if "📋 My auctions" in tab_map:
    with tab_map["📋 My auctions"]:
        st.subheader("Auctions you've posted")
        mine = manager.my_auctions(user)
        if not mine:
            st.info("You haven't posted any auctions yet.")
        else:
            for auction in sorted(mine, key=lambda a: a.get_id()):
                render_auction_card(auction, user, allow_bid=False)

if "🎉 Won items" in tab_map:
    with tab_map["🎉 Won items"]:
        st.subheader("Items you've won")
        won = manager.won_items(user)
        if not won:
            st.info("You haven't won any items yet.")
        else:
            for item in won:
                with st.container(border=True):
                    st.markdown(f"**{item.get_name()}** · _{item.get_category()}_")
                    st.caption(item.get_description())
                    st.write(f"Winning price paid at: ${item.get_starting_price():.2f} starting price")

if "💳 Transaction history" in tab_map:
    with tab_map["💳 Transaction history"]:
        st.subheader("Your transaction history")
        history = manager.transaction_history_for(user)
        if not history:
            st.info("No transactions found.")
        else:
            st.table(
                {
                    "Auction #": [t[0] for t in history],
                    "Amount": [f"${t[1]:.2f}" for t in history],
                }
            )

st.divider()
with st.expander("🛠️ Developer tools (for testing auction endings without waiting)"):
    st.caption(
        "Force every currently active auction to end right now, so you can see "
        "winners get declared without waiting hours for a real timer."
    )
    if st.button("Force-end all active auctions"):
        for a in manager.get_active_auctions():
            a.force_end_now()
        msgs = manager.process_ended_auctions()
        st.session_state.just_ended.extend(msgs)
        st.rerun()
