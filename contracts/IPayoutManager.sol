// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IPayoutManager {
    function deposit(uint256 orderId, address client, address provider) external payable;
    function releasePayment(uint256 orderId) external;
    function refundClient(uint256 orderId) external;
}
