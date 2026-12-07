SET FOREIGN_KEY_CHECKS=0;
CREATE TABLE IF NOT EXISTS `assistant_conversations` (
  `id` char(36) NOT NULL,
  `owner` char(64) NOT NULL,
  `title` varchar(100) NOT NULL,
  `analysis_context` json NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_assistant_owner` (`owner`,`updated_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `assistant_turns` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `conversation_id` char(36) NOT NULL,
  `request_id` varchar(64) NOT NULL,
  `fingerprint` char(64) NOT NULL,
  `question` text NOT NULL,
  `status` varchar(16) NOT NULL DEFAULT 'pending',
  `response` json DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `reply_to` json DEFAULT NULL,
  `entry_context` json DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_assistant_request` (`conversation_id`,`request_id`),
  KEY `idx_assistant_turns` (`conversation_id`,`id`),
  CONSTRAINT `assistant_turns_ibfk_1` FOREIGN KEY (`conversation_id`) REFERENCES `assistant_conversations` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `case_change_events` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `version_id` int NOT NULL,
  `operation_id` bigint DEFAULT NULL,
  `case_uid` varchar(80) NOT NULL,
  `change_type` varchar(16) NOT NULL,
  `existed_before` tinyint(1) NOT NULL DEFAULT '0',
  `existed_after` tinyint(1) NOT NULL DEFAULT '0',
  `before_json` json DEFAULT NULL,
  `after_json` json DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_cce_version` (`version_id`),
  KEY `idx_cce_operation` (`operation_id`),
  KEY `idx_cce_case_uid` (`case_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `cases` (
  `id` int NOT NULL AUTO_INCREMENT,
  `type` varchar(255) DEFAULT NULL,
  `gender` varchar(255) DEFAULT NULL,
  `age` varchar(255) DEFAULT NULL,
  `time` varchar(255) DEFAULT NULL,
  `content` varchar(2000) DEFAULT NULL,
  `docName` varchar(255) DEFAULT NULL,
  `docHospital` varchar(255) DEFAULT NULL,
  `department` varchar(255) DEFAULT NULL,
  `detailUrl` varchar(2555) DEFAULT NULL,
  `height` varchar(255) DEFAULT NULL,
  `weight` varchar(255) DEFAULT NULL,
  `illDuration` varchar(255) DEFAULT NULL,
  `allergy` varchar(255) DEFAULT NULL,
  `published_at` date DEFAULT NULL COMMENT '来源可核实的完整日期',
  `year_known` tinyint NOT NULL DEFAULT '0' COMMENT '1=年份可核实 0=仅月日',
  `crawled_at` datetime DEFAULT NULL COMMENT '采集时间',
  `source` varchar(32) NOT NULL DEFAULT 'haodf' COMMENT '数据来源',
  `is_mock` tinyint NOT NULL DEFAULT '0' COMMENT '1=模拟数据',
  `content_hash` char(64) DEFAULT NULL COMMENT '内容指纹',
  `case_uid` varchar(80) DEFAULT NULL COMMENT '稳定内部病例追踪标识',
  PRIMARY KEY (`id`),
  KEY `idx_cases_content_hash` (`content_hash`),
  KEY `idx_cases_published_at` (`published_at`),
  KEY `idx_cases_source` (`source`),
  KEY `idx_cases_case_uid` (`case_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `cases_snapshot` (
  `id` int NOT NULL AUTO_INCREMENT,
  `version_id` int NOT NULL,
  `case_id` int DEFAULT NULL,
  `type` varchar(255) DEFAULT NULL,
  `gender` varchar(255) DEFAULT NULL,
  `age` varchar(255) DEFAULT NULL,
  `time` varchar(255) DEFAULT NULL,
  `content` text,
  `docName` varchar(255) DEFAULT NULL,
  `docHospital` varchar(255) DEFAULT NULL,
  `department` varchar(255) DEFAULT NULL,
  `detailUrl` varchar(2555) DEFAULT NULL,
  `height` varchar(255) DEFAULT NULL,
  `weight` varchar(255) DEFAULT NULL,
  `illDuration` varchar(255) DEFAULT NULL,
  `allergy` varchar(255) DEFAULT NULL,
  `case_uid` varchar(80) DEFAULT NULL,
  `published_at` date DEFAULT NULL,
  `year_known` tinyint NOT NULL DEFAULT '0',
  `crawled_at` datetime DEFAULT NULL,
  `source` varchar(32) DEFAULT NULL,
  `is_mock` tinyint NOT NULL DEFAULT '0',
  `content_hash` char(64) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_version_id` (`version_id`),
  KEY `idx_cs_case_uid` (`case_uid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `change_operations` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `op_type` varchar(32) NOT NULL,
  `trigger_mode` varchar(32) NOT NULL,
  `source_code` varchar(128) DEFAULT NULL,
  `target_disease` varchar(64) DEFAULT NULL,
  `crawl_run_id` bigint DEFAULT NULL,
  `import_batch_id` bigint DEFAULT NULL,
  `rollback_target_version_id` int DEFAULT NULL,
  `checked_count` int NOT NULL DEFAULT '0',
  `unchanged_count` int NOT NULL DEFAULT '0',
  `inserted_count` int NOT NULL DEFAULT '0',
  `updated_count` int NOT NULL DEFAULT '0',
  `removed_count` int NOT NULL DEFAULT '0',
  `operator` varchar(64) DEFAULT '系统',
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_change_ops_type` (`op_type`,`created_at`),
  KEY `idx_change_ops_run` (`crawl_run_id`),
  KEY `idx_change_ops_batch` (`import_batch_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crawl_links` (
  `source_key` varchar(80) NOT NULL,
  `review_needed` tinyint(1) DEFAULT '0',
  PRIMARY KEY (`source_key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crawl_memberships` (
  `source_key` varchar(80) NOT NULL,
  `code` varchar(64) NOT NULL,
  `list_hash` char(64) DEFAULT NULL,
  `last_detail` datetime DEFAULT NULL,
  `checked_at` datetime DEFAULT NULL,
  PRIMARY KEY (`source_key`,`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crawl_runs` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `code` varchar(64) NOT NULL,
  `mode` varchar(12) NOT NULL,
  `state` varchar(16) NOT NULL,
  `started` datetime NOT NULL,
  `finished` datetime DEFAULT NULL,
  `page_no` int DEFAULT '0',
  `inserted` int DEFAULT '0',
  `updated` int DEFAULT '0',
  `unchanged` int DEFAULT '0',
  `failed` int DEFAULT '0',
  `review_count` int DEFAULT '0',
  `message` varchar(512) DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `by_source` (`code`,`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crawl_schedule` (
  `code` varchar(64) NOT NULL,
  `selected` tinyint(1) NOT NULL DEFAULT '0',
  `next_due` datetime DEFAULT NULL,
  `daily_pending` tinyint(1) NOT NULL DEFAULT '0',
  `resume_page` int NOT NULL DEFAULT '1',
  `last_change` datetime DEFAULT NULL,
  `generation` bigint NOT NULL DEFAULT '0',
  PRIMARY KEY (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `crawl_settings` (
  `id` int NOT NULL,
  `realtime` tinyint(1) NOT NULL DEFAULT '0',
  `daily` tinyint(1) NOT NULL DEFAULT '1',
  `minutes` int NOT NULL DEFAULT '10',
  `heartbeat` datetime DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `data_sources` (
  `id` int NOT NULL AUTO_INCREMENT,
  `code` varchar(64) NOT NULL,
  `name` varchar(255) NOT NULL,
  `disease` varchar(255) NOT NULL,
  `type` varchar(50) NOT NULL DEFAULT '爬虫',
  `description` varchar(512) DEFAULT NULL,
  `enabled` tinyint(1) NOT NULL DEFAULT '1',
  `status` varchar(50) NOT NULL DEFAULT 'idle',
  `last_run_at` datetime DEFAULT NULL,
  `last_success_at` datetime DEFAULT NULL,
  `last_delta` int DEFAULT '0',
  `total_records` int DEFAULT '0',
  `last_message` varchar(1024) DEFAULT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `data_versions` (
  `id` int NOT NULL AUTO_INCREMENT,
  `name` varchar(255) NOT NULL,
  `version_code` varchar(64) NOT NULL,
  `operator` varchar(255) DEFAULT '系统',
  `action` varchar(64) NOT NULL,
  `description` varchar(1024) DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `total_records` int DEFAULT '0',
  `delta_records` int DEFAULT '0',
  `operation_id` bigint DEFAULT NULL COMMENT '关联来源操作 ID',
  `page_no` int DEFAULT NULL COMMENT '分页提交页码',
  `checked_count` int NOT NULL DEFAULT '0' COMMENT '本次检查条数',
  `unchanged_count` int NOT NULL DEFAULT '0' COMMENT '内容未变条数',
  `inserted_count` int NOT NULL DEFAULT '0' COMMENT '新增条数',
  `updated_count` int NOT NULL DEFAULT '0' COMMENT '修订条数',
  `removed_count` int NOT NULL DEFAULT '0' COMMENT '移除条数',
  `snapshot_schema_ver` tinyint NOT NULL DEFAULT '1' COMMENT '快照字段版本 1=旧版 2=含v2完整字段',
  PRIMARY KEY (`id`),
  KEY `idx_dv_operation_id` (`operation_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `import_batches` (
  `id` bigint NOT NULL AUTO_INCREMENT,
  `filename` varchar(255) DEFAULT NULL,
  `mode` varchar(16) NOT NULL DEFAULT 'import' COMMENT 'import/precheck',
  `total_read` int NOT NULL DEFAULT '0',
  `inserted` int NOT NULL DEFAULT '0',
  `skipped_duplicate` int NOT NULL DEFAULT '0',
  `failed` int NOT NULL DEFAULT '0',
  `detail` json DEFAULT NULL,
  `operator` varchar(64) NOT NULL DEFAULT '数据导入',
  `created_at` datetime DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_import_batches_created` (`created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE IF NOT EXISTS `report_templates` (
  `id` varchar(64) NOT NULL,
  `name` varchar(255) NOT NULL,
  `type` varchar(50) NOT NULL,
  `scene` varchar(255) DEFAULT NULL,
  `status` varchar(20) NOT NULL DEFAULT 'draft',
  `version` varchar(20) NOT NULL DEFAULT '1.0',
  `blocks_json` json NOT NULL,
  `versions_json` json DEFAULT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
SET FOREIGN_KEY_CHECKS=1;
