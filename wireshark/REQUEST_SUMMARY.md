# Request Data Extraction Summary

## Overview
Successfully extracted HTTP request data from 3 pcapng files using scapy.

## File 1: test1.pcapng
**Total Requests: 4**

### Request #1
- **Timestamp:** 1768296798.1244154
- **Source:** 192.168.48.41:57111
- **Destination:** 154.85.41.14:80
- **Method:** POST
- **Path:** /kvenjoyweb/cgi_bin
- **Host:** 154.85.41.14
- **Body (Base64):** `LUU5RDUtNEM0OUVGNDhDOTA2L6APlRMcRGVFO8F7fDzM0kwMYOgY9A==`

### Request #2
- **Timestamp:** 1768296802.4647927
- **Source:** 192.168.48.41:49826
- **Destination:** 150.171.27.11:80
- **Method:** GET
- **Path:** /browsernetworktime/time/1/current?cup2key=2:sYFsQoYC7TpZDjiVWyyDSLSLXMFx9QDiTgv0rDA3F0Q&cup2hreq=e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
- **Host:** edge.microsoft.com
- **Note:** Network time synchronization request to Microsoft Edge service

### Request #3
- **Timestamp:** 1768296804.2216756
- **Source:** 192.168.48.41:57111
- **Destination:** 154.85.41.14:80
- **Method:** POST
- **Path:** /kvenjoyweb/drawsoftapp
- **Host:** 154.85.41.14
- **Body (Base64):** Large base64-encoded payload (truncated in display)
- **Note:** This appears to be a large data upload to the drawsoftapp endpoint

### Request #4
- **Timestamp:** 1768296806.502326
- **Source:** 192.168.48.41:49827
- **Destination:** 192.168.48.102:80
- **Method:** POST
- **Path:** /upload
- **Host:** 192.168.48.102:80
- **Body:** Multipart form data
  - Field: `clear` = `/`
  - Content-Type: text/plain; charset=UTF-8

---

## File 2: test1_repeatedthelast.pcapng
**Total Requests: 1**

### Request #1
- **Timestamp:** 1768298238.3105383
- **Source:** 192.168.48.41:53001
- **Destination:** 154.85.41.14:80
- **Method:** POST
- **Path:** /kvenjoyweb/cgi_bin
- **Host:** 154.85.41.14
- **Body (Base64):** `LUU5RDUtNEM0OUVGNDhDOepbiq2BaL17VII99lHUoZjj7s9nWztl9w==`
- **Note:** Similar to Request #1 from test1.pcapng but with different base64 payload

---

## File 3: test2.pcapng
**Total Requests: 1**

### Request #1
- **Timestamp:** 1768300126.5780723
- **Source:** 192.168.48.41:51116
- **Destination:** 192.168.48.102:80
- **Method:** POST
- **Path:** /upload
- **Host:** 192.168.48.102:80
- **Body:** Multipart form data
  - Field: `clear` = `/`
  - Content-Type: text/plain; charset=UTF-8
- **Note:** Similar to Request #4 from test1.pcapng

---

## Key Observations

1. **Primary Communication:**
   - Device at `192.168.48.41` is making requests
   - Main external server: `154.85.41.14:80` (kvenjoyweb endpoints)
   - Local server: `192.168.48.102:80` (upload endpoint)
   - Microsoft Edge time sync: `edge.microsoft.com`

2. **Endpoints:**
   - `/kvenjoyweb/cgi_bin` - Appears to be a CGI binary endpoint
   - `/kvenjoyweb/drawsoftapp` - Drawing/software application endpoint
   - `/upload` - File upload endpoint on local network

3. **Data Format:**
   - Base64-encoded payloads in POST requests to kvenjoyweb endpoints
   - Multipart form data for upload endpoint
   - GET request for network time synchronization

4. **Pattern:**
   - test1.pcapng shows a complete sequence: cgi_bin → time sync → drawsoftapp → upload
   - test1_repeatedthelast.pcapng shows a repeated cgi_bin request
   - test2.pcapng shows a standalone upload request

---

## Extracted Files
- `test1_extracted_requests.txt` - Full details of all requests from test1.pcapng
- `test1_repeatedthelast_extracted_requests.txt` - Full details from test1_repeatedthelast.pcapng
- `test2_extracted_requests.txt` - Full details from test2.pcapng
