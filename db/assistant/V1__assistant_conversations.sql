CREATE TABLE IF NOT EXISTS `assistant_conversations` (
  `id` char(36) NOT NULL,
  `owner` char(64) NOT NULL,
  `title` varchar(100) NOT NULL,
  `analysis_context` json NOT NULL,
  `created_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `pinned` BOOLEAN NOT NULL DEFAULT FALSE,
  `favorite` BOOLEAN NOT NULL DEFAULT FALSE,
  `pinned_at` DATETIME(6) NULL,
  KEY `idx_conversation_order` (`owner`,`pinned`,`pinned_at`,`updated_at`),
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
