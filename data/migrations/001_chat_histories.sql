-- public.chat_histories definition

-- Drop table

-- DROP TABLE public.chat_histories;

CREATE TABLE IF NOT EXISTS public.chat_histories (
	id serial4 NOT NULL,
	session_id varchar(255) NOT NULL,
	message jsonb NOT NULL,
	CONSTRAINT chat_histories_pkey PRIMARY KEY (id)
);
