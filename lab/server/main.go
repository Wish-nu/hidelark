// A tiny pretend internet for the lab: ordinary DNS, encrypted DNS and four sites.
package main

import (
	"crypto/ecdh"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"encoding/pem"
	"flag"
	"fmt"
	"io"
	"log"
	"math/big"
	"net"
	"net/http"
	"os"
	"strings"
	"sync"
	"time"

	"golang.org/x/net/dns/dnsmessage"
)

const (
	shop      = "ordinary-shop.test"
	clinic    = "private-clinic.test" // supports Encrypted Client Hello
	front     = "shared-host.test"    // the only name an observer sees for the clinic
	plain     = "plain-site.test"     // http only
	tracker   = "trackertest.org"     // on Firefox's built-in list of test trackers
	dnsName   = "dns.quad9.net"       // stands in for the real service inside the lab
	modern    = "modern-site.test"    // has an IPv6 address too
	moved     = "moved-site.test"     // sends you on to www.moved-site.test
	movedTo   = "www.moved-site.test"
	kept      = "kept-site.test" // the browser keeps a copy and asks if it changed
	typeHTTPS = dnsmessage.Type(65)
)

var addresses = map[string][4]byte{
	shop: {203, 0, 113, 10}, clinic: {203, 0, 113, 20}, front: {203, 0, 113, 20},
	tracker: {203, 0, 113, 30}, plain: {203, 0, 113, 40}, dnsName: {9, 9, 9, 9},
	kept: {203, 0, 113, 70}, modern: {203, 0, 113, 50}, moved: {203, 0, 113, 60}, movedTo: {203, 0, 113, 60},
}

// Documentation-only IPv6 addresses, for the sites that have one.
var addresses6 = map[string]string{modern: "2001:db8::50", moved: "2001:db8::60", movedTo: "2001:db8::60"}

func must(err error) {
	if err != nil {
		log.Fatal(err)
	}
}

// echConfig builds the public key a browser needs to hide the site name (RFC 9849).
func echConfig(public []byte) []byte {
	u16 := binary.BigEndian.AppendUint16
	body := []byte{1}        // config id
	body = u16(body, 0x0020) // X25519
	body = append(u16(body, uint16(len(public))), public...)
	body = u16(u16(u16(body, 4), 0x0001), 0x0001) // HKDF-SHA256 with AES-128-GCM
	body = append(body, 0, byte(len(front)))      // no length limit hint, then the public name
	body = append(body, front...)
	body = u16(body, 0) // no extensions
	return append(u16(u16(nil, 0xfe0d), uint16(len(body))), body...)
}

func answer(query []byte, ech []byte) ([]byte, string, error) {
	var message dnsmessage.Message
	if err := message.Unpack(query); err != nil || len(message.Questions) != 1 {
		return nil, "", fmt.Errorf("bad DNS question")
	}
	question := message.Questions[0]
	name := strings.ToLower(strings.TrimSuffix(question.Name.String(), "."))
	reply := dnsmessage.Message{Header: dnsmessage.Header{ID: message.ID, Response: true,
		RecursionDesired: true, RecursionAvailable: true}, Questions: message.Questions}
	address, known := addresses[name]
	header := dnsmessage.ResourceHeader{Name: question.Name, Type: question.Type,
		Class: dnsmessage.ClassINET, TTL: 300}
	switch {
	case !known:
		reply.RCode = dnsmessage.RCodeNameError
	case question.Type == dnsmessage.TypeA:
		reply.Answers = []dnsmessage.Resource{{Header: header, Body: &dnsmessage.AResource{A: address}}}
	case question.Type == dnsmessage.TypeAAAA && addresses6[name] != "":
		var long [16]byte
		copy(long[:], net.ParseIP(addresses6[name]))
		reply.Answers = []dnsmessage.Resource{{Header: header, Body: &dnsmessage.AAAAResource{AAAA: long}}}
	case question.Type == typeHTTPS && name == clinic:
		u16 := binary.BigEndian.AppendUint16
		list := append(u16(nil, uint16(len(ech))), ech...)
		data := []byte{0, 1, 0, 0, 1, 0, 3, 2, 'h', '2'} // priority 1, same name, alpn=h2
		data = append(u16(u16(data, 5), uint16(len(list))), list...)
		reply.Answers = []dnsmessage.Resource{{Header: header,
			Body: &dnsmessage.UnknownResource{Type: typeHTTPS, Data: data}}}
	}
	packed, err := reply.Pack()
	return packed, name, err
}

func plainDNS(listen string, ech []byte) {
	connection, err := net.ListenPacket("udp", listen)
	must(err)
	buffer := make([]byte, 4096)
	for {
		n, client, err := connection.ReadFrom(buffer)
		must(err)
		if reply, _, err := answer(buffer[:n], ech); err == nil {
			connection.WriteTo(reply, client)
		}
	}
}

func makeCertificates(caPath string) tls.Certificate {
	caKey, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	must(err)
	ca := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "Privacy lab CA"},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(72 * time.Hour),
		IsCA: true, BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign}
	caDER, err := x509.CreateCertificate(rand.Reader, ca, ca, &caKey.PublicKey, caKey)
	must(err)
	must(os.WriteFile(caPath, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: caDER}), 0o644))
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	must(err)
	leaf := &x509.Certificate{SerialNumber: big.NewInt(2), Subject: pkix.Name{CommonName: "lab sites"},
		NotBefore: ca.NotBefore, NotAfter: ca.NotAfter, KeyUsage: x509.KeyUsageDigitalSignature,
		ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth},
		DNSNames:    []string{shop, clinic, front, tracker, dnsName, modern, moved, movedTo, kept}, IPAddresses: []net.IP{{9, 9, 9, 9}}}
	der, err := x509.CreateCertificate(rand.Reader, leaf, ca, &key.PublicKey, caKey)
	must(err)
	return tls.Certificate{Certificate: [][]byte{der}, PrivateKey: key}
}

func main() {
	role := flag.String("role", "web", "web, or dns for the provider's ordinary DNS")
	keyPath := flag.String("ech", "ech.key", "file shared by both roles")
	caPath := flag.String("ca", "ca.pem", "where to write the lab certificate")
	logPath := flag.String("log", "visits.jsonl", "what the sites themselves saw")
	flag.Parse()

	if *role == "key" {
		key, err := ecdh.X25519().GenerateKey(rand.Reader)
		must(err)
		must(os.WriteFile(*keyPath, key.Bytes(), 0o600))
		return
	}
	raw, err := os.ReadFile(*keyPath)
	must(err)
	key, err := ecdh.X25519().NewPrivateKey(raw)
	must(err)
	ech := echConfig(key.PublicKey().Bytes())
	if *role == "dns" {
		plainDNS("10.77.0.1:53", ech)
	}

	file, err := os.Create(*logPath)
	must(err)
	var lock sync.Mutex
	handler := http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		host := strings.Split(r.Host, ":")[0]
		entry := map[string]any{"site": host, "path": r.URL.Path, "cookie": r.Header.Get("Cookie"),
			"hidden_name": r.TLS != nil && r.TLS.ECHAccepted, "encrypted": r.TLS != nil,
			"protocol": r.Proto, "from": r.RemoteAddr}
		if r.URL.Path == "/dns-query" {
			query, _ := io.ReadAll(r.Body)
			if r.Method == http.MethodGet {
				query, _ = base64.RawURLEncoding.DecodeString(r.URL.Query().Get("dns"))
			}
			reply, name, err := answer(query, ech)
			if err != nil {
				http.Error(w, "bad question", 400)
				return
			}
			entry["lookup"] = name
			w.Header().Set("Content-Type", "application/dns-message")
			w.Write(reply)
		} else if host == moved {
			http.Redirect(w, r, "https://"+movedTo+"/", http.StatusMovedPermanently)
		} else if host == kept && r.Header.Get("If-None-Match") != "" {
			w.WriteHeader(http.StatusNotModified)
		} else if host == tracker {
			if r.Header.Get("Cookie") == "" {
				w.Header().Set("Set-Cookie", fmt.Sprintf("id=%d; Secure; SameSite=None; Path=/; Max-Age=9999", time.Now().UnixNano()))
			}
			w.Header().Set("Content-Type", "text/javascript")
			w.Header().Set("Cache-Control", "no-store")
			fmt.Fprint(w, "document.title += ' (tracked)';")
		} else {
			w.Header().Set("Content-Type", "text/html")
			if host == kept {
				w.Header().Set("Cache-Control", "max-age=0, must-revalidate")
				w.Header().Set("ETag", `"1"`)
			} else {
				w.Header().Set("Cache-Control", "no-store")
			}
			fmt.Fprintf(w, "<!doctype html><title>%s</title><h1>%s</h1>", host, host)
			if r.TLS != nil {
				fmt.Fprintf(w, "<script src=\"https://%s/t.js\"></script>", tracker)
			}
		}
		lock.Lock()
		defer lock.Unlock()
		json.NewEncoder(file).Encode(entry)
	})
	go func() { must(http.ListenAndServe("203.0.113.40:80", handler)) }()
	server := &http.Server{Handler: handler, TLSConfig: &tls.Config{
		Certificates: []tls.Certificate{makeCertificates(*caPath)}, MinVersion: tls.VersionTLS12,
		EncryptedClientHelloKeys: []tls.EncryptedClientHelloKey{{Config: ech, PrivateKey: key.Bytes(), SendAsRetry: true}}}}
	listen := []string{"203.0.113.10", "203.0.113.20", "203.0.113.30", "203.0.113.50", "203.0.113.60", "203.0.113.70"}
	if _, err := os.Stat("/proc/net/if_inet6"); err == nil {
		listen = append(listen, "2001:db8::50", "2001:db8::60")
	}
	for _, address := range listen {
		listener, err := net.Listen("tcp", net.JoinHostPort(address, "443"))
		must(err)
		go func() { must(server.ServeTLS(listener, "", "")) }()
	}
	listener, err := net.Listen("tcp", "9.9.9.9:443")
	must(err)
	must(server.ServeTLS(listener, "", ""))
}
