"""Blockchain layer: loads addresses/ABIs and signs transactions with a private
key that lives ONLY in memory (never written to disk or shown in the GUI)."""
import json
from pathlib import Path

from eth_account import Account
from web3 import Web3

BASE = Path(__file__).parent
STATUS = ["Created", "Funded", "Delivered", "Completed", "Refunded", "Cancelled", "Disputed"]


def _load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class Backend:
    def __init__(self, rpc_url="http://127.0.0.1:8545"):
        self.w3 = Web3(Web3.HTTPProvider(rpc_url))
        if not self.w3.is_connected():
            raise ConnectionError(f"Cannot connect to {rpc_url}. Is the Hardhat node running?")
        addresses = _load_json(BASE / "addresses.json")
        self.market = self.w3.eth.contract(
            address=Web3.to_checksum_address(addresses["ServiceMarketplace"]),
            abi=_load_json(BASE / "abi" / "ServiceMarketplace.json"),
        )
        self.payout = self.w3.eth.contract(
            address=Web3.to_checksum_address(addresses["PayoutManager"]),
            abi=_load_json(BASE / "abi" / "PayoutManager.json"),
        )
        self._account = None  # LocalAccount, in memory only

    # ---- account handling ----
    def load_key(self, private_key: str):
        key = private_key.strip()
        if not key.startswith("0x"):
            key = "0x" + key
        self._account = Account.from_key(key)  # raises ValueError if invalid
        return self._account.address

    def logout(self):
        self._account = None

    @property
    def address(self):
        return self._account.address if self._account else None

    def balance_eth(self, address=None):
        addr = address or self.address
        return Web3.from_wei(self.w3.eth.get_balance(addr), "ether")

    # ---- transactions ----
    def send(self, fn, value_wei=0):
        """Build, sign locally with the in-memory key, send and wait for receipt."""
        if not self._account:
            raise RuntimeError("Load a private key first.")
        tx = fn.build_transaction({
            "from": self._account.address,
            "value": value_wei,
            "nonce": self.w3.eth.get_transaction_count(self._account.address),
            "chainId": self.w3.eth.chain_id,
        })
        signed = self._account.sign_transaction(tx)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt.status != 1:
            raise RuntimeError("Transaction reverted.")
        return receipt

    # ---- marketplace actions ----
    def create_order(self, provider, description, price_eth, duration_s):
        price = Web3.to_wei(price_eth, "ether")
        receipt = self.send(self.market.functions.createOrder(
            Web3.to_checksum_address(provider), description, price, int(duration_s)))
        ev = self.market.events.OrderCreated().process_receipt(receipt)
        return ev[0]["args"]["orderId"] if ev else None

    def pay_order(self, order_id):
        price = self.market.functions.getOrder(int(order_id)).call()[4]
        return self.send(self.market.functions.payOrder(int(order_id)), value_wei=price)

    def cancel_order(self, oid):       return self.send(self.market.functions.cancelOrder(int(oid)))
    def confirm_delivery(self, oid):   return self.send(self.market.functions.confirmDelivery(int(oid)))
    def mark_delivered(self, oid):     return self.send(self.market.functions.markDelivered(int(oid)))
    def refund_order(self, oid):       return self.send(self.market.functions.refundOrder(int(oid)))
    def open_dispute(self, oid):       return self.send(self.market.functions.openDispute(int(oid)))
    def resolve_dispute(self, oid, pay_provider):
        return self.send(self.market.functions.resolveDispute(int(oid), bool(pay_provider)))

    # ---- payout manager (owner) ----
    def set_fee(self, bps):            return self.send(self.payout.functions.setFeeBps(int(bps)))
    def withdraw_fees(self, to):       return self.send(self.payout.functions.withdrawFees(Web3.to_checksum_address(to)))

    # ---- reads ----
    def get_order(self, oid):
        o = self.market.functions.getOrder(int(oid)).call()
        return {
            "id": o[0], "client": o[1], "provider": o[2], "description": o[3],
            "price_eth": Web3.from_wei(o[4], "ether"), "deadline": o[5],
            "status": STATUS[o[6]], "created_at": o[7],
        }

    def my_orders(self):
        a = self.address
        c = self.market.functions.getClientOrders(a).call()
        p = self.market.functions.getProviderOrders(a).call()
        return sorted(set(c) | set(p))

    def escrow(self, oid):
        c, p, amount, settled = self.payout.functions.escrows(int(oid)).call()
        return {"client": c, "provider": p, "amount_eth": Web3.from_wei(amount, "ether"), "settled": settled}

    def payout_info(self):
        f = self.payout.functions
        return {
            "owner": f.owner().call(),
            "fee_bps": f.feeBps().call(),
            "collected_fees_eth": Web3.from_wei(f.collectedFees().call(), "ether"),
            "total_escrowed_eth": Web3.from_wei(f.totalEscrowed().call(), "ether"),
        }

    def is_owner(self):
        return self.address and self.address.lower() == self.market.functions.owner().call().lower()
