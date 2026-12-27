
/*!40101 SET @OLD_CHARACTER_SET_CLIENT=@@CHARACTER_SET_CLIENT */;
/*!40101 SET @OLD_CHARACTER_SET_RESULTS=@@CHARACTER_SET_RESULTS */;
/*!40101 SET @OLD_COLLATION_CONNECTION=@@COLLATION_CONNECTION */;
/*!50503 SET NAMES utf8mb4 */;
/*!40103 SET @OLD_TIME_ZONE=@@TIME_ZONE */;
/*!40103 SET TIME_ZONE='+00:00' */;
/*!40014 SET @OLD_UNIQUE_CHECKS=@@UNIQUE_CHECKS, UNIQUE_CHECKS=0 */;
/*!40014 SET @OLD_FOREIGN_KEY_CHECKS=@@FOREIGN_KEY_CHECKS, FOREIGN_KEY_CHECKS=0 */;
/*!40101 SET @OLD_SQL_MODE=@@SQL_MODE, SQL_MODE='NO_AUTO_VALUE_ON_ZERO' */;
/*!40111 SET @OLD_SQL_NOTES=@@SQL_NOTES, SQL_NOTES=0 */;
SET @MYSQLDUMP_TEMP_LOG_BIN = @@SESSION.SQL_LOG_BIN;
SET @@SESSION.SQL_LOG_BIN= 0;
SET @@GLOBAL.GTID_PURGED=/*!80000 '+'*/ '34b92fd4-eda5-11f1-b671-faf0c71205e1:1-473';
DROP TABLE IF EXISTS `authority`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `authority` (
  `designation` varchar(50) NOT NULL,
  `name` varchar(100) NOT NULL,
  `mobile` varchar(15) NOT NULL,
  `password` varchar(128) NOT NULL,
  PRIMARY KEY (`designation`),
  UNIQUE KEY `mobile` (`mobile`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `employee`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `employee` (
  `emp_id` int NOT NULL AUTO_INCREMENT,
  `nid` varchar(17) NOT NULL,
  `name` varchar(100) NOT NULL,
  `mobile` varchar(11) NOT NULL,
  `joining_date` date NOT NULL,
  `status` varchar(10) NOT NULL DEFAULT 'Active',
  `password` varchar(128) DEFAULT NULL,
  `salary` decimal(10,2) NOT NULL,
  `department` varchar(50) NOT NULL,
  `designation` varchar(50) NOT NULL,
  `can_signup` varchar(3) NOT NULL DEFAULT 'Yes',
  PRIMARY KEY (`emp_id`),
  UNIQUE KEY `nid` (`nid`),
  UNIQUE KEY `mobile` (`mobile`),
  CONSTRAINT `chk_can_signup` CHECK ((`can_signup` in (_utf8mb4'Yes',_utf8mb4'No'))),
  CONSTRAINT `chk_mobile` CHECK (regexp_like(`mobile`,_utf8mb4'^01[0-9]{9}$')),
  CONSTRAINT `chk_nid` CHECK (regexp_like(`nid`,_utf8mb4'^([0-9]{10}|[0-9]{13}|[0-9]{17})$')),
  CONSTRAINT `chk_salary` CHECK ((`salary` >= 0)),
  CONSTRAINT `chk_status` CHECK ((`status` in (_utf8mb4'Active',_utf8mb4'Inactive')))
) ENGINE=InnoDB AUTO_INCREMENT=201000073 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `staff`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `staff` (
  `emp_id` int NOT NULL,
  PRIMARY KEY (`emp_id`),
  CONSTRAINT `staff_ibfk_1` FOREIGN KEY (`emp_id`) REFERENCES `employee` (`emp_id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `staff_change`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `staff_change` (
  `change_id` int NOT NULL AUTO_INCREMENT,
  `emp_id` int DEFAULT NULL,
  `changed_by` varchar(100) NOT NULL,
  `operation` varchar(10) NOT NULL,
  `changed_on` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `old_salary` decimal(10,2) DEFAULT NULL,
  `new_salary` decimal(10,2) DEFAULT NULL,
  `old_dept` varchar(50) DEFAULT NULL,
  `new_dept` varchar(50) DEFAULT NULL,
  `old_designation` varchar(50) DEFAULT NULL,
  `new_designation` varchar(50) DEFAULT NULL,
  PRIMARY KEY (`change_id`),
  KEY `emp_id` (`emp_id`),
  KEY `changed_by` (`changed_by`),
  CONSTRAINT `staff_change_ibfk_1` FOREIGN KEY (`emp_id`) REFERENCES `staff` (`emp_id`) ON DELETE SET NULL,
  CONSTRAINT `staff_change_ibfk_2` FOREIGN KEY (`changed_by`) REFERENCES `authority` (`designation`),
  CONSTRAINT `chk_operation` CHECK ((`operation` in (_utf8mb4'Add',_utf8mb4'Edit',_utf8mb4'Delete')))
) ENGINE=InnoDB AUTO_INCREMENT=14 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `finance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `finance` (
  `fin_id` int NOT NULL AUTO_INCREMENT,
  `created_by` int DEFAULT NULL,
  `type` varchar(10) NOT NULL,
  `description` varchar(255) NOT NULL,
  `amount` decimal(12,2) NOT NULL,
  `record_date` date NOT NULL,
  `attachment` varchar(255) DEFAULT NULL,
  `status` varchar(10) NOT NULL DEFAULT 'Pending',
  `in_books` tinyint NOT NULL DEFAULT '0',
  PRIMARY KEY (`fin_id`),
  KEY `created_by` (`created_by`),
  CONSTRAINT `finance_ibfk_1` FOREIGN KEY (`created_by`) REFERENCES `employee` (`emp_id`) ON DELETE SET NULL,
  CONSTRAINT `chk_fin_amount` CHECK ((`amount` > 0)),
  CONSTRAINT `chk_fin_books` CHECK ((`in_books` in (0,1))),
  CONSTRAINT `chk_fin_status` CHECK ((`status` in (_utf8mb4'Pending',_utf8mb4'Accepted',_utf8mb4'Rejected',_utf8mb4'Deleted'))),
  CONSTRAINT `chk_fin_type` CHECK ((`type` in (_utf8mb4'Income',_utf8mb4'Expense',_utf8mb4'Assets')))
) ENGINE=InnoDB AUTO_INCREMENT=1008 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `finance_request`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `finance_request` (
  `req_id` int NOT NULL AUTO_INCREMENT,
  `fin_id` int NOT NULL,
  `submitted_by` int DEFAULT NULL,
  `operation` varchar(10) NOT NULL,
  `type` varchar(10) DEFAULT NULL,
  `description` varchar(255) DEFAULT NULL,
  `amount` decimal(12,2) DEFAULT NULL,
  `record_date` date DEFAULT NULL,
  `attachment` varchar(255) DEFAULT NULL,
  `reason` varchar(255) DEFAULT NULL,
  `request_date` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `status` varchar(10) NOT NULL DEFAULT 'Pending',
  PRIMARY KEY (`req_id`),
  KEY `fin_id` (`fin_id`),
  KEY `submitted_by` (`submitted_by`),
  CONSTRAINT `finance_request_ibfk_1` FOREIGN KEY (`fin_id`) REFERENCES `finance` (`fin_id`),
  CONSTRAINT `finance_request_ibfk_2` FOREIGN KEY (`submitted_by`) REFERENCES `employee` (`emp_id`) ON DELETE SET NULL,
  CONSTRAINT `chk_req_amount` CHECK (((`amount` is null) or (`amount` > 0))),
  CONSTRAINT `chk_req_operation` CHECK ((`operation` in (_utf8mb4'Add',_utf8mb4'Edit',_utf8mb4'Delete'))),
  CONSTRAINT `chk_req_status` CHECK ((`status` in (_utf8mb4'Pending',_utf8mb4'Approved',_utf8mb4'Rejected'))),
  CONSTRAINT `chk_req_type` CHECK (((`type` is null) or (`type` in (_utf8mb4'Income',_utf8mb4'Expense',_utf8mb4'Assets'))))
) ENGINE=InnoDB AUTO_INCREMENT=13 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `request_approval`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `request_approval` (
  `req_id` int NOT NULL,
  `authority` varchar(100) NOT NULL,
  `decision` varchar(10) NOT NULL DEFAULT 'Pending',
  `decision_date` datetime DEFAULT NULL,
  `decision_comment` varchar(255) DEFAULT NULL,
  PRIMARY KEY (`req_id`,`authority`),
  KEY `authority` (`authority`),
  CONSTRAINT `request_approval_ibfk_1` FOREIGN KEY (`req_id`) REFERENCES `finance_request` (`req_id`) ON DELETE CASCADE,
  CONSTRAINT `request_approval_ibfk_2` FOREIGN KEY (`authority`) REFERENCES `authority` (`designation`),
  CONSTRAINT `chk_appr_decision` CHECK ((`decision` in (_utf8mb4'Pending',_utf8mb4'Approved',_utf8mb4'Rejected')))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `worker`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `worker` (
  `emp_id` int NOT NULL,
  `worker_type` varchar(30) NOT NULL,
  `line_no` int DEFAULT NULL,
  PRIMARY KEY (`emp_id`),
  KEY `line_no` (`line_no`),
  CONSTRAINT `worker_ibfk_1` FOREIGN KEY (`emp_id`) REFERENCES `employee` (`emp_id`) ON DELETE CASCADE,
  CONSTRAINT `worker_ibfk_2` FOREIGN KEY (`line_no`) REFERENCES `production_line` (`line_no`) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `attendance`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `attendance` (
  `att_id` int NOT NULL AUTO_INCREMENT,
  `emp_id` int NOT NULL,
  `marked_by` int DEFAULT NULL,
  `att_date` date NOT NULL,
  `in_time` time NOT NULL,
  `out_time` time DEFAULT NULL,
  `break_minutes` int DEFAULT NULL,
  `night_shift` varchar(3) NOT NULL DEFAULT 'No',
  `night_minutes` int DEFAULT NULL,
  PRIMARY KEY (`att_id`),
  UNIQUE KEY `emp_id` (`emp_id`,`att_date`),
  KEY `marked_by` (`marked_by`),
  CONSTRAINT `attendance_ibfk_1` FOREIGN KEY (`emp_id`) REFERENCES `employee` (`emp_id`) ON DELETE CASCADE,
  CONSTRAINT `attendance_ibfk_2` FOREIGN KEY (`marked_by`) REFERENCES `employee` (`emp_id`) ON DELETE SET NULL,
  CONSTRAINT `attendance_chk_1` CHECK ((`night_shift` in (_utf8mb4'Yes',_utf8mb4'No'))),
  CONSTRAINT `attendance_chk_2` CHECK (((`night_shift` = _utf8mb4'Yes') or (`out_time` is null) or (`out_time` > `in_time`))),
  CONSTRAINT `attendance_chk_3` CHECK (((`break_minutes` is null) or (`break_minutes` >= 0))),
  CONSTRAINT `attendance_chk_4` CHECK (((`night_minutes` is null) or (`night_minutes` >= 0)))
) ENGINE=InnoDB AUTO_INCREMENT=7 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_line`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `production_line` (
  `line_no` int NOT NULL,
  PRIMARY KEY (`line_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_update`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `production_update` (
  `update_id` int NOT NULL AUTO_INCREMENT,
  `line_no` int NOT NULL,
  `prod_date` date NOT NULL,
  `start_hour` int NOT NULL,
  `end_hour` int NOT NULL,
  `total_pieces` int NOT NULL,
  `entered_by` int DEFAULT NULL,
  PRIMARY KEY (`update_id`),
  UNIQUE KEY `line_no` (`line_no`,`prod_date`,`start_hour`,`end_hour`),
  KEY `entered_by` (`entered_by`),
  CONSTRAINT `production_update_ibfk_1` FOREIGN KEY (`line_no`) REFERENCES `production_line` (`line_no`),
  CONSTRAINT `production_update_ibfk_2` FOREIGN KEY (`entered_by`) REFERENCES `employee` (`emp_id`) ON DELETE SET NULL,
  CONSTRAINT `production_update_chk_1` CHECK (((`start_hour` >= 0) and (`start_hour` <= 23))),
  CONSTRAINT `production_update_chk_2` CHECK (((`end_hour` >= 1) and (`end_hour` <= 24))),
  CONSTRAINT `production_update_chk_3` CHECK ((`end_hour` > `start_hour`)),
  CONSTRAINT `production_update_chk_4` CHECK ((`total_pieces` >= 0))
) ENGINE=InnoDB AUTO_INCREMENT=3 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
DROP TABLE IF EXISTS `production_entry`;
/*!40101 SET @saved_cs_client     = @@character_set_client */;
/*!50503 SET character_set_client = utf8mb4 */;
CREATE TABLE `production_entry` (
  `entry_id` int NOT NULL AUTO_INCREMENT,
  `update_id` int NOT NULL,
  `emp_id` int NOT NULL,
  `process` varchar(80) DEFAULT NULL,
  `pieces` int DEFAULT NULL,
  PRIMARY KEY (`entry_id`),
  UNIQUE KEY `update_id` (`update_id`,`emp_id`),
  KEY `emp_id` (`emp_id`),
  CONSTRAINT `production_entry_ibfk_1` FOREIGN KEY (`update_id`) REFERENCES `production_update` (`update_id`) ON DELETE CASCADE,
  CONSTRAINT `production_entry_ibfk_2` FOREIGN KEY (`emp_id`) REFERENCES `employee` (`emp_id`) ON DELETE CASCADE,
  CONSTRAINT `production_entry_chk_1` CHECK (((`pieces` is null) or (`pieces` >= 0)))
) ENGINE=InnoDB AUTO_INCREMENT=21 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
/*!40101 SET character_set_client = @saved_cs_client */;
SET @@SESSION.SQL_LOG_BIN = @MYSQLDUMP_TEMP_LOG_BIN;
/*!40103 SET TIME_ZONE=@OLD_TIME_ZONE */;

/*!40101 SET SQL_MODE=@OLD_SQL_MODE */;
/*!40014 SET FOREIGN_KEY_CHECKS=@OLD_FOREIGN_KEY_CHECKS */;
/*!40014 SET UNIQUE_CHECKS=@OLD_UNIQUE_CHECKS */;
/*!40101 SET CHARACTER_SET_CLIENT=@OLD_CHARACTER_SET_CLIENT */;
/*!40101 SET CHARACTER_SET_RESULTS=@OLD_CHARACTER_SET_RESULTS */;
/*!40101 SET COLLATION_CONNECTION=@OLD_COLLATION_CONNECTION */;
/*!40111 SET SQL_NOTES=@OLD_SQL_NOTES */;

