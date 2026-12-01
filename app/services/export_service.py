
import io
import re
import pandas as pd


class ExportService:

    RESULT_COLUMNS = [
        "classification",
        "status code",
        "domain",
        "domainprovider",
    ]

    def get_filtered_df(self, df, email_column, filter_fn):
        rows = []

        for _, row in df.iterrows():
            emails = [
                e.strip()
                for e in re.split(r"[,;]", str(row[email_column]))
                if e.strip()
            ]

            classes = [
                c.strip()
                for c in str(row["classification"]).split(",")
                if c.strip()
            ]

            statuses = [
                s.strip()
                for s in str(row["status code"]).split(",")
                if s.strip()
            ]

            matches = [
                i for i in range(len(emails))
                if i < len(classes)
                and i < len(statuses)
                and filter_fn(classes[i], statuses[i])
            ]

            if not matches:
                continue

            new_row = row.copy()

            new_row[email_column] = ",".join(
                emails[i] for i in matches
            )

            new_row["classification"] = ",".join(
                classes[i] for i in matches
            )

            new_row["status code"] = ",".join(
                statuses[i] for i in matches
            )

            for column in ["domain", "domainprovider"]:
                if column in new_row:
                    values = [
                        value.strip()
                        for value in str(new_row[column]).split(",")
                        if value.strip()
                    ]

                    new_row[column] = ",".join(
                        values[i]
                        for i in matches
                        if i < len(values)
                    )

            rows.append(new_row)

        if rows:
            return pd.DataFrame(rows)

        return pd.DataFrame(columns=df.columns)

    def create_excel(
    self,
    df,
    email_column,
    export_mode="all",
    selected_columns=None,
    ):
        output = io.BytesIO()

        filters = {
            "Delivery": lambda c, s: c == "delivery",
            "Undelivery": lambda c, s: c == "undelivery",
            "mail_box_full": lambda c, s: (
                c == "delivery" and s == "mailboxFull"
            ),
            "Risky_Protected": lambda c, s: (
                c == "Risky" and s == "providerProtected"
            ),
            "Retrying_Mails": lambda c, s: (
                c == "Risky"
                and s in [
                    "smtpError",
                    "dnsError",
                    "smtpConnectionTimeout",
                ]
            ),
            "Catch_All": lambda c, s: (
                c == "Risky" and s == "catchAllCharacterized"
            ),
        }

        with pd.ExcelWriter(
            output,
            engine="xlsxwriter"
        ) as writer:

            df.to_excel(
                writer,
                index=False,
                sheet_name="All_Data"
            )

            for sheet_name, filter_fn in filters.items():
                filtered_df = self.get_filtered_df(
                    df,
                    email_column,
                    filter_fn
                )

                filtered_df.to_excel(
                    writer,
                    index=False,
                    sheet_name=sheet_name
                )

        output.seek(0)
        return output

    def create_csv(self, df):
        output = io.BytesIO()

        output.write(
            df.to_csv(index=False).encode("utf-8-sig")
        )

        output.seek(0)
        return output
    
    