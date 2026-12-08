-- Chạy riêng bằng SSMS/sqlcmd, ngoài transaction. Không DROP database.
USE master;
GO
IF DB_ID(N'EventTicketManagementDB') IS NULL
    EXEC(N'CREATE DATABASE EventTicketManagementDB COLLATE Vietnamese_100_CI_AS');
GO
USE EventTicketManagementDB;
GO
-- Không thay collation database đã tồn tại; kiểm tra trước khi dùng.
SELECT name, collation_name FROM sys.databases WHERE name = N'EventTicketManagementDB';
GO
