// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./IPayoutManager.sol";

contract ServiceMarketplace {
    enum Status { Created, Funded, Delivered, Completed, Refunded, Cancelled, Disputed }

    struct Order {
        uint256 id;
        address client;
        address provider;
        string description;
        uint256 price;
        uint256 deadline;
        Status status;
        uint256 createdAt;
    }

    address public owner;
    IPayoutManager public payoutManager;
    uint256 public orderCount;

    mapping(uint256 => Order) private orders;
    mapping(address => uint256[]) private clientOrders;
    mapping(address => uint256[]) private providerOrders;

    event OrderCreated(uint256 indexed orderId, address indexed client, address indexed provider, uint256 price, uint256 deadline);
    event OrderPaid(uint256 indexed orderId, address indexed client, uint256 amount);
    event OrderDelivered(uint256 indexed orderId);
    event OrderCompleted(uint256 indexed orderId);
    event OrderRefunded(uint256 indexed orderId);
    event OrderCancelled(uint256 indexed orderId);
    event DisputeOpened(uint256 indexed orderId, address indexed by);

    modifier onlyOwner() {
        require(msg.sender == owner, "Marketplace: not owner");
        _;
    }

    modifier orderExists(uint256 id) {
        require(id > 0 && id <= orderCount, "Marketplace: no such order");
        _;
    }

    constructor(address _payoutManager) {
        require(_payoutManager != address(0), "Marketplace: zero address");
        owner = msg.sender;
        payoutManager = IPayoutManager(_payoutManager);
    }

    function createOrder(address provider, string calldata description, uint256 price, uint256 durationSeconds)
        external
        returns (uint256 id)
    {
        require(provider != address(0) && provider != msg.sender, "Marketplace: bad provider");
        require(price > 0, "Marketplace: price is zero");
        require(durationSeconds > 0, "Marketplace: duration is zero");

        id = ++orderCount;
        orders[id] = Order({
            id: id,
            client: msg.sender,
            provider: provider,
            description: description,
            price: price,
            deadline: block.timestamp + durationSeconds,
            status: Status.Created,
            createdAt: block.timestamp
        });
        clientOrders[msg.sender].push(id);
        providerOrders[provider].push(id);
        emit OrderCreated(id, msg.sender, provider, price, orders[id].deadline);
    }

    function payOrder(uint256 id) external payable orderExists(id) {
        Order storage o = orders[id];
        require(msg.sender == o.client, "Marketplace: not client");
        require(o.status == Status.Created, "Marketplace: not payable");
        require(msg.value == o.price, "Marketplace: wrong amount");

        o.status = Status.Funded;
        payoutManager.deposit{value: msg.value}(id, o.client, o.provider);
        emit OrderPaid(id, msg.sender, msg.value);
    }

    function cancelOrder(uint256 id) external orderExists(id) {
        Order storage o = orders[id];
        require(msg.sender == o.client, "Marketplace: not client");
        require(o.status == Status.Created, "Marketplace: cannot cancel");
        o.status = Status.Cancelled;
        emit OrderCancelled(id);
    }

    function confirmDelivery(uint256 id) external orderExists(id) {
        Order storage o = orders[id];
        require(msg.sender == o.client, "Marketplace: not client");
        require(o.status == Status.Delivered, "Marketplace: not delivered");
        o.status = Status.Completed;
        payoutManager.releasePayment(id);
        emit OrderCompleted(id);
    }

    function markDelivered(uint256 id) external orderExists(id) {
        Order storage o = orders[id];
        require(msg.sender == o.provider, "Marketplace: not provider");
        require(o.status == Status.Funded, "Marketplace: not funded");
        o.status = Status.Delivered;
        emit OrderDelivered(id);
    }

    function refundOrder(uint256 id) external orderExists(id) {
        Order storage o = orders[id];
        if (msg.sender == o.provider) {
            require(o.status == Status.Funded || o.status == Status.Delivered, "Marketplace: cannot refund");
        } else if (msg.sender == o.client) {
            require(o.status == Status.Funded, "Marketplace: cannot refund");
            require(block.timestamp > o.deadline, "Marketplace: deadline not passed");
        } else {
            revert("Marketplace: not participant");
        }
        o.status = Status.Refunded;
        payoutManager.refundClient(id);
        emit OrderRefunded(id);
    }

    function openDispute(uint256 id) external orderExists(id) {
        Order storage o = orders[id];
        require(msg.sender == o.client || msg.sender == o.provider, "Marketplace: not participant");
        require(o.status == Status.Funded || o.status == Status.Delivered, "Marketplace: cannot dispute");
        o.status = Status.Disputed;
        emit DisputeOpened(id, msg.sender);
    }

    function resolveDispute(uint256 id, bool payProvider) external onlyOwner orderExists(id) {
        Order storage o = orders[id];
        require(o.status == Status.Disputed, "Marketplace: not disputed");
        if (payProvider) {
            o.status = Status.Completed;
            payoutManager.releasePayment(id);
            emit OrderCompleted(id);
        } else {
            o.status = Status.Refunded;
            payoutManager.refundClient(id);
            emit OrderRefunded(id);
        }
    }

    function getOrder(uint256 id) external view orderExists(id) returns (Order memory) {
        return orders[id];
    }

    function getClientOrders(address client) external view returns (uint256[] memory) {
        return clientOrders[client];
    }

    function getProviderOrders(address provider) external view returns (uint256[] memory) {
        return providerOrders[provider];
    }
}
