// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./IPayoutManager.sol";

contract PayoutManager is IPayoutManager {
    struct Escrow {
        address client;
        address provider;
        uint256 amount;
        bool settled;
    }

    address public owner;
    address public marketplace;
    uint256 public feeBps;            
    uint256 public constant MAX_FEE_BPS = 1000; 
    uint256 public collectedFees;
    uint256 public totalEscrowed;

    mapping(uint256 => Escrow) public escrows;

    bool private _locked;

    event MarketplaceSet(address indexed marketplace);
    event Deposited(uint256 indexed orderId, address indexed client, address indexed provider, uint256 amount);
    event ProviderPaid(uint256 indexed orderId, address indexed provider, uint256 amount, uint256 fee);
    event ClientRefunded(uint256 indexed orderId, address indexed client, uint256 amount);
    event FeeUpdated(uint256 newFeeBps);
    event FeesWithdrawn(address indexed to, uint256 amount);

    modifier onlyOwner() {
        require(msg.sender == owner, "PayoutManager: not owner");
        _;
    }

    modifier onlyMarketplace() {
        require(msg.sender == marketplace, "PayoutManager: not marketplace");
        _;
    }

    modifier nonReentrant() {
        require(!_locked, "PayoutManager: reentrant");
        _locked = true;
        _;
        _locked = false;
    }

    constructor(uint256 _feeBps) {
        require(_feeBps <= MAX_FEE_BPS, "PayoutManager: fee too high");
        owner = msg.sender;
        feeBps = _feeBps;
    }

    function setMarketplace(address _marketplace) external onlyOwner {
        require(marketplace == address(0), "PayoutManager: already set");
        require(_marketplace != address(0), "PayoutManager: zero address");
        marketplace = _marketplace;
        emit MarketplaceSet(_marketplace);
    }

    function setFeeBps(uint256 _feeBps) external onlyOwner {
        require(_feeBps <= MAX_FEE_BPS, "PayoutManager: fee too high");
        feeBps = _feeBps;
        emit FeeUpdated(_feeBps);
    }

    function deposit(uint256 orderId, address client, address provider)
        external
        payable
        override
        onlyMarketplace
    {
        require(msg.value > 0, "PayoutManager: no value");
        require(escrows[orderId].amount == 0, "PayoutManager: already funded");
        escrows[orderId] = Escrow(client, provider, msg.value, false);
        totalEscrowed += msg.value;
        emit Deposited(orderId, client, provider, msg.value);
    }

    function releasePayment(uint256 orderId) external override onlyMarketplace nonReentrant {
        Escrow storage e = escrows[orderId];
        require(e.amount > 0 && !e.settled, "PayoutManager: nothing to pay");
        e.settled = true;
        totalEscrowed -= e.amount;

        uint256 fee = (e.amount * feeBps) / 10_000;
        uint256 payout = e.amount - fee;
        collectedFees += fee;

        (bool ok, ) = payable(e.provider).call{value: payout}("");
        require(ok, "PayoutManager: payout failed");
        emit ProviderPaid(orderId, e.provider, payout, fee);
    }

    function refundClient(uint256 orderId) external override onlyMarketplace nonReentrant {
        Escrow storage e = escrows[orderId];
        require(e.amount > 0 && !e.settled, "PayoutManager: nothing to refund");
        e.settled = true;
        totalEscrowed -= e.amount;

        (bool ok, ) = payable(e.client).call{value: e.amount}("");
        require(ok, "PayoutManager: refund failed");
        emit ClientRefunded(orderId, e.client, e.amount);
    }

    function withdrawFees(address payable to) external onlyOwner nonReentrant {
        uint256 amount = collectedFees;
        require(amount > 0, "PayoutManager: no fees");
        collectedFees = 0;
        (bool ok, ) = to.call{value: amount}("");
        require(ok, "PayoutManager: withdraw failed");
        emit FeesWithdrawn(to, amount);
    }
}
