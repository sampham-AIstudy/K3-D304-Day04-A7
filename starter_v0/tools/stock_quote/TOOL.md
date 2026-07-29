# Stock Quote Tool

## Purpose
Tra cứu giá và thông tin thị trường tài chính cho một mã cổ phiếu (ticker symbol).

## When to use
- Người dùng yêu cầu kiểm tra giá cổ phiếu, chỉ số chứng khoán hoặc biến động thị trường theo mã cụ thể (ví dụ: AAPL, TSLA, NVDA, VNM).

## When NOT to use
- Không dùng cho tìm kiếm tin tức chung (dùng `lookup`).
- Không dùng cho bài đăng trên mạng xã hội (dùng `social_search` hoặc `timeline`).

## Parameters
- `symbol` (string, required): Mã chứng khoán / ticker symbol (ví dụ: 'AAPL', 'TSLA', 'VNM').
- `market` (string, optional): Thị trường ('US' hoặc 'VN', mặc định 'US').

## Contract
Trả về dict dạng:
```json
{
  "symbol": "AAPL",
  "market": "US",
  "price": 220.5,
  "currency": "USD",
  "change_percent": "+1.2%"
}
```
