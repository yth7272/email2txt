#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EML 파일을 텍스트로 변환하는 스크립트
사내 용어집 생성을 위한 메일 본문 추출
"""

import os
import email
from email import policy
from email.parser import BytesParser
import re
from pathlib import Path
from html import unescape
from datetime import datetime


class EMLToTextConverter:
    """EML 파일을 읽기 쉬운 텍스트로 변환하는 클래스"""

    def __init__(self, input_dir, output_dir):
        """
        Args:
            input_dir: EML 파일이 있는 디렉토리 경로
            output_dir: 변환된 TXT 파일을 저장할 디렉토리 경로
        """
        self.input_dir = Path(input_dir)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def html_to_text(self, html_content):
        """HTML 내용을 텍스트로 변환"""
        if not html_content:
            return ""

        # HTML 태그 제거 및 기본적인 정리
        text = html_content

        # <br>, <p> 태그를 줄바꿈으로 변환
        text = re.sub(r'<br\s*/?>', '\n', text, flags=re.IGNORECASE)
        text = re.sub(r'</p>', '\n\n', text, flags=re.IGNORECASE)
        text = re.sub(r'<p[^>]*>', '', text, flags=re.IGNORECASE)

        # <div> 태그도 줄바꿈으로
        text = re.sub(r'</div>', '\n', text, flags=re.IGNORECASE)
        text = re.sub(r'<div[^>]*>', '', text, flags=re.IGNORECASE)

        # 리스트 항목
        text = re.sub(r'<li[^>]*>', '• ', text, flags=re.IGNORECASE)
        text = re.sub(r'</li>', '\n', text, flags=re.IGNORECASE)

        # 모든 HTML 태그 제거
        text = re.sub(r'<[^>]+>', '', text)

        # HTML 엔티티 디코딩
        text = unescape(text)

        # 연속된 빈 줄 정리
        text = re.sub(r'\n{3,}', '\n\n', text)

        # 앞뒤 공백 제거
        text = text.strip()

        return text

    def decode_header(self, header_value):
        """이메일 헤더 디코딩"""
        if header_value is None:
            return ""

        decoded_parts = email.header.decode_header(header_value)
        result = []

        for content, encoding in decoded_parts:
            if isinstance(content, bytes):
                try:
                    if encoding:
                        result.append(content.decode(encoding))
                    else:
                        # 인코딩 정보가 없으면 여러 인코딩 시도
                        for enc in ['utf-8', 'euc-kr', 'cp949', 'iso-8859-1']:
                            try:
                                result.append(content.decode(enc))
                                break
                            except:
                                continue
                        else:
                            result.append(content.decode('utf-8', errors='ignore'))
                except:
                    result.append(str(content))
            else:
                result.append(str(content))

        return ''.join(result)

    def extract_body(self, msg):
        """메일 본문 추출"""
        text_body = ""
        html_body = ""

        if msg.is_multipart():
            for part in msg.walk():
                content_type = part.get_content_type()
                content_disposition = str(part.get("Content-Disposition", ""))

                # 첨부파일이 아닌 경우만 처리
                if "attachment" not in content_disposition:
                    if content_type == "text/plain":
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                # 인코딩 추측 및 디코딩
                                charset = part.get_content_charset() or 'utf-8'
                                try:
                                    text_body += payload.decode(charset, errors='ignore')
                                except:
                                    text_body += payload.decode('utf-8', errors='ignore')
                        except:
                            pass

                    elif content_type == "text/html":
                        try:
                            payload = part.get_payload(decode=True)
                            if payload:
                                charset = part.get_content_charset() or 'utf-8'
                                try:
                                    html_body += payload.decode(charset, errors='ignore')
                                except:
                                    html_body += payload.decode('utf-8', errors='ignore')
                        except:
                            pass
        else:
            # 단일 파트 메시지
            content_type = msg.get_content_type()
            try:
                payload = msg.get_payload(decode=True)
                if payload:
                    charset = msg.get_content_charset() or 'utf-8'
                    try:
                        decoded = payload.decode(charset, errors='ignore')
                    except:
                        decoded = payload.decode('utf-8', errors='ignore')

                    if content_type == "text/plain":
                        text_body = decoded
                    elif content_type == "text/html":
                        html_body = decoded
            except:
                pass

        # 텍스트 본문이 있으면 그것을 사용, 없으면 HTML을 텍스트로 변환
        if text_body.strip():
            return text_body.strip()
        elif html_body.strip():
            return self.html_to_text(html_body)
        else:
            return ""

    def convert_eml_to_txt(self, eml_path):
        """EML 파일을 TXT로 변환"""
        try:
            # EML 파일 읽기
            with open(eml_path, 'rb') as f:
                msg = BytesParser(policy=policy.default).parse(f)

            # 헤더 정보 추출
            subject = self.decode_header(msg.get('Subject', '(제목 없음)'))
            from_addr = self.decode_header(msg.get('From', ''))
            to_addr = self.decode_header(msg.get('To', ''))
            cc_addr = self.decode_header(msg.get('Cc', ''))
            date = msg.get('Date', '')

            # 본문 추출
            body = self.extract_body(msg)

            # TXT 형식으로 포맷팅
            txt_content = []
            txt_content.append("=" * 80)
            txt_content.append(f"제목: {subject}")
            txt_content.append(f"발신자: {from_addr}")
            if to_addr:
                txt_content.append(f"수신자: {to_addr}")
            if cc_addr:
                txt_content.append(f"참조: {cc_addr}")
            txt_content.append(f"날짜: {date}")
            txt_content.append("=" * 80)
            txt_content.append("")
            txt_content.append(body)
            txt_content.append("")

            return '\n'.join(txt_content)

        except Exception as e:
            return f"[오류] 파일 처리 실패: {str(e)}"

    def convert_all(self):
        """디렉토리 내 모든 EML 파일 변환"""
        eml_files = list(self.input_dir.glob("*.eml"))

        if not eml_files:
            print(f"[오류] {self.input_dir}에 EML 파일이 없습니다.")
            return

        print(f"[발견] {len(eml_files)}개의 EML 파일을 찾았습니다.")
        print(f"[출력] 디렉토리: {self.output_dir}")
        print()

        success_count = 0
        fail_count = 0

        for eml_file in eml_files:
            print(f"처리 중: {eml_file.name}...", end=" ")

            try:
                # 변환
                txt_content = self.convert_eml_to_txt(eml_file)

                # 출력 파일명 생성
                output_filename = eml_file.stem + ".txt"
                output_path = self.output_dir / output_filename

                # TXT 파일 저장
                with open(output_path, 'w', encoding='utf-8') as f:
                    f.write(txt_content)

                print("[완료]")
                success_count += 1

            except Exception as e:
                print(f"[실패] 오류: {str(e)}")
                fail_count += 1

        print()
        print(f"[완료] 성공: {success_count}개, 실패: {fail_count}개")


def main():
    """메인 함수"""
    import argparse

    parser = argparse.ArgumentParser(
        description='EML 파일을 텍스트로 변환하여 용어 추출을 준비합니다.',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
사용 예시:
  python eml_to_txt.py
  python eml_to_txt.py -i D:\\mail\\messages -o D:\\mail\\converted
  python eml_to_txt.py --input /path/to/eml --output /path/to/txt
        """
    )

    parser.add_argument(
        '-i', '--input',
        default=r'D:\mail\messages',
        help='EML 파일이 있는 디렉토리 (기본값: D:\\mail\\messages)'
    )

    parser.add_argument(
        '-o', '--output',
        default=r'D:\mail\converted_txt',
        help='변환된 TXT 파일을 저장할 디렉토리 (기본값: D:\\mail\\converted_txt)'
    )

    args = parser.parse_args()

    print("[시작] EML -> TXT 변환 시작")
    print()

    converter = EMLToTextConverter(args.input, args.output)
    converter.convert_all()


if __name__ == "__main__":
    main()
