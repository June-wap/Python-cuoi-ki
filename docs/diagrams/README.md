# Danh mục sơ đồ
8 file Mermaid: erd, use_case, architecture, registration_flow, ticket_generation_flow, checkin_flow, registration_sequence, checkin_sequence.

`use_case.mmd` dùng flowchart actor → use case tương đương UML, không dùng cú pháp usecaseDiagram chưa phổ biến. ERD hiển thị cột nghiệp vụ; CreatedAt/UpdatedAt/RowVersion xem Dictionary. Quan hệ Users→Payments/History/Audit có đầu FK nullable; nét quan hệ tổng quan không thể hiện hết optional actor. Các FK ghép/unique xem DDL để tránh hiểu ERD là ràng buộc đầy đủ.

Xuất ảnh bằng Mermaid CLI khi đã cài Node và browser dependency:
```powershell
npx --yes --package @mermaid-js/mermaid-cli mmdc -i docs/diagrams/erd.mmd -o docs/diagrams/erd.svg
```
Có thể mở .mmd bằng Mermaid preview của editor. Không đưa dữ liệu cá nhân lên dịch vụ render công khai. Trạng thái parser validation được ghi tại docs/12_validation_report.md, không suy ra từ việc file tồn tại.
